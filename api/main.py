"""
Viperball Simulation API
FastAPI wrapper around the Viperball engine
"""

import json
from engine.thirteen import DEPTH as _EXPANSION_DEPTH
import sys
import os
import uuid
import time
import random
import asyncio
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional
from dataclasses import asdict
from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

def _load_pixellab_key() -> str:
    """Return the PixelLab API key from environment (set via Fly.io secrets)."""
    return os.environ.get("PIXELLAB_API_KEY", "")
# --- Core engine imports (loaded eagerly via engine/__init__.py) ---
from engine import ViperballEngine, load_team_from_json, get_available_teams, get_available_styles, OFFENSE_STYLES
from engine.season import (
    Season, TeamRecord, Game, WeeklyPoll, PollRanking,
    load_teams_from_directory, load_teams_with_states, create_season, get_recommended_bowl_count, BOWL_TIERS,
    get_non_conference_slots, get_available_non_conference_opponents,
    estimate_team_prestige_from_roster, is_buy_game, BUY_GAME_NIL_BONUS,
    MAX_CONFERENCE_GAMES,
    auto_assign_rivalries,
    load_coaching_staffs_from_directory,
    generate_history,
)
from engine.dynasty import create_dynasty, Dynasty
from engine.player_card import player_to_card
from engine.ai_coach import auto_assign_all_teams, get_scheme_label, load_team_identity
from engine.stable_hash import stable_hash
from engine.game_engine import WEATHER_CONDITIONS, DEFENSE_STYLES, POSITION_TAGS, Player, assign_archetype, ST_SCHEMES

# --- Deferred imports (loaded on first use to speed up startup) ---
# engine.pro_league, engine.draftyqueenz, engine.recruiting,
# engine.transfer_portal, engine.nil_system, engine.injuries,
# engine.awards, engine.db, engine.conference_names, engine.geography,
# scripts.generate_rosters — all imported inside endpoint functions.


app = FastAPI(title="Viperball Simulation API", version="1.0.0")


# The last few unexpected errors, so they can be read from /api/health in a
# browser when the server logs are out of reach.
import collections as _collections
_RECENT_ERRORS = _collections.deque(maxlen=10)


@app.exception_handler(Exception)
async def _api_crash(request, exc):
    """An unexpected error in an API call: log it in full, keep a short note
    for /api/health, and answer with a detail that names the error so the
    page that made the call can show it."""
    import traceback as _tb
    from fastapi.responses import JSONResponse
    logging.getLogger("viperball").exception("API call failed: %s %s", request.method, request.url.path)
    frames = _tb.extract_tb(exc.__traceback__)[-4:]
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    where = [f"{os.path.relpath(f.filename, root)}:{f.lineno} in {f.name}" for f in frames]
    text = f"{type(exc).__name__}: {str(exc)[:240]}"
    _RECENT_ERRORS.appendleft({
        "at": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
        "call": f"{request.method} {request.url.path}",
        "error": text, "where": where,
    })
    return JSONResponse({"detail": f"Something went wrong on the server ({text})"}, status_code=500)


def _restore_db_from_hub():
    """Re-seed the saves DB from the hub's snapshot after a deploy.

    This app has no volume, so every deploy wipes data/viperball.db with
    the rootfs. The cross-sport hub (quarterback/vroomtv) pulls a snapshot
    of it every sync interval and serves it back at /download/viperball —
    so on boot, if the DB file is missing, we pull the latest snapshot
    and saved leagues / box scores survive the deploy. No-op when the
    file exists (plain machine restarts keep the disk) or when
    RESTORE_DB_URL / RESTORE_TOKEN aren't configured.
    """
    import urllib.request
    from engine import db as _vdb

    url = os.environ.get("RESTORE_DB_URL")
    # Optional auth: EXPORT_TOKEN is the secret already shared with the hub.
    # The hub's download route is open when it has no tokens configured.
    token = os.environ.get("RESTORE_TOKEN") or os.environ.get("EXPORT_TOKEN")
    path = _vdb.get_db_path()
    if not url or path.exists():
        return
    log = logging.getLogger("viperball.restore")
    try:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=120) as resp:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".restore")
            with open(tmp, "wb") as out:
                while chunk := resp.read(1 << 20):
                    out.write(chunk)
        if path.exists():
            # Someone simmed while we were downloading — their fresh data
            # beats our old snapshot.
            tmp.unlink()
            return
        tmp.replace(path)
        log.info("Restored saves DB from hub (%d bytes)", path.stat().st_size)
    except Exception:
        log.warning("Saves DB restore skipped (hub unreachable or no snapshot)",
                    exc_info=True)


# Run in the background so the port opens immediately — a blocking 34MB+
# download before bind() looks like "app not listening" to Fly's checks.
import threading as _threading  # noqa: E402
_threading.Thread(target=_restore_db_from_hub, daemon=True,
                  name="db-restore").start()


@app.get("/export/db")
def export_db(request: Request):
    """Stream a consistent snapshot of the saves DB.

    Token-protected feed for the cross-sport hub (quarterback/vroomtv).
    Responds 404 unless EXPORT_TOKEN is configured and matched, so the
    route is invisible on instances that haven't opted in.
    """
    import sqlite3
    import tempfile
    from engine import db as _vdb
    from starlette.background import BackgroundTask
    from starlette.responses import FileResponse

    # Open by default — this data is already public on the site itself.
    # Setting EXPORT_TOKEN locks the route to requests carrying it.
    token = os.environ.get("EXPORT_TOKEN")
    supplied = request.headers.get("authorization", "").removeprefix("Bearer ").strip() \
        or request.query_params.get("token", "")
    if token and supplied != token:
        raise HTTPException(status_code=404)
    src_path = str(_vdb.get_db_path())
    if not os.path.exists(src_path):
        raise HTTPException(status_code=404)
    # Drop box_score rows for sessions that no longer live in memory so
    # the hub never sees ghost college leagues from abandoned runs.
    try:
        _vdb.prune_orphan_box_scores(sessions.keys())
    except Exception:
        logger.debug("box_score prune skipped", exc_info=True)
    # Never export an empty store: after a deploy wipes the (volume-less)
    # disk, a fresh DB must not overwrite the hub's last good snapshot —
    # that snapshot is what restores us.
    try:
        chk = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
        n = chk.execute("SELECT COUNT(*) FROM saves").fetchone()[0]
        chk.close()
    except sqlite3.Error:
        raise HTTPException(status_code=404)
    if n == 0:
        raise HTTPException(status_code=404)
    # Cheap change detection so the hub can skip unchanged downloads
    # (DB + WAL sidecar; writes land in the WAL first).
    from starlette.responses import Response as StarletteResponse
    parts = []
    for p in (src_path, src_path + "-wal"):
        try:
            st = os.stat(p)
            parts.append(f"{st.st_mtime_ns}-{st.st_size}")
        except OSError:
            parts.append("0")
    etag = '"' + ".".join(parts) + '"'
    if request.headers.get("if-none-match") == etag:
        return StarletteResponse(status_code=304)
    fd, snap_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
    dst = sqlite3.connect(snap_path)
    src.backup(dst)  # consistent even mid-write (WAL-safe)
    dst.close()
    src.close()
    return FileResponse(snap_path, media_type="application/x-sqlite3",
                        filename="viperball.db", headers={"ETag": etag},
                        background=BackgroundTask(os.unlink, snap_path))


from starlette.responses import RedirectResponse as StarletteRedirect


# Pure ASGI middleware instead of BaseHTTPMiddleware — avoids interfering
# with WebSocket upgrade requests (known Starlette BaseHTTPMiddleware issue).
class DomainRedirectMiddleware:
    """Redirect viperball.xyz root to the stats site."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            host = headers.get(b"host", b"").decode().split(":")[0]
            if host == "viperball.xyz" and scope["path"] == "/":
                response = StarletteRedirect("/stats/", status_code=302)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


app.add_middleware(DomainRedirectMiddleware)

# Mount the stats site as a sub-application so its Mount entry takes
# precedence over NiceGUI's catch-all Mount("").  With include_router the
# individual APIRoutes were checked first but /stats (no trailing slash)
# fell through to NiceGUI before the redirect-slashes logic could fire.
from stats_site.router import router as stats_router
from fastapi.responses import RedirectResponse, StreamingResponse

# Redirect /stats → /stats/ (this APIRoute is checked before the Mount below)
@app.get("/stats", include_in_schema=False)
def _stats_redirect():
    return RedirectResponse("/stats/", status_code=301)

@app.get("/favicon.ico", include_in_schema=False)
def _favicon_redirect():
    return RedirectResponse("/stats/pwa/favicon.ico", status_code=307)

_stats_app = FastAPI()
from stats_site.pwa import router as pwa_router
_stats_app.include_router(pwa_router)
_stats_app.include_router(stats_router)


# Errors on stats pages render as a site page instead of raw JSON. Anything
# that asked for JSON (job polls, exports, the API) still gets JSON.
from starlette.exceptions import HTTPException as _StarletteHTTPException
from fastapi.exception_handlers import http_exception_handler as _default_http_handler


@_stats_app.exception_handler(_StarletteHTTPException)
async def _stats_error_page(request, exc):
    wants_html = "text/html" in (request.headers.get("accept") or "") and not request.url.path.endswith(".json")
    if not wants_html:
        return await _default_http_handler(request, exc)
    from stats_site.router import templates as _tpl
    return _tpl.TemplateResponse(request, "error.html", {
        "request": request, "status": exc.status_code, "detail": str(exc.detail or ""),
        "section": "",
    }, status_code=exc.status_code)

@_stats_app.exception_handler(Exception)
async def _stats_crash_page(request, exc):
    """Any error a stats page did not expect: log it in full and show the
    site's error page with a way back, never the bare server error text."""
    import logging
    logging.getLogger("viperball").exception("Stats page failed: %s %s", request.method, request.url.path)
    wants_html = "text/html" in (request.headers.get("accept") or "") and not request.url.path.endswith(".json")
    if not wants_html:
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "Internal error"}, status_code=500)
    from stats_site.router import templates as _tpl
    return _tpl.TemplateResponse(request, "error.html", {
        "request": request, "status": 500,
        "detail": "Something broke on our side. Use the menu or go back to return to your game",
        "section": "",
    }, status_code=500)

# Serve generated pixel-art face images at /stats/static/faces/<player_id>.png
from starlette.staticfiles import StaticFiles as _StaticFiles
_STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "stats_site", "static")
os.makedirs(os.path.join(_STATIC_DIR, "faces"), exist_ok=True)
_stats_app.mount("/static", _StaticFiles(directory=_STATIC_DIR), name="stats-static")

app.mount("/stats", _stats_app)

# ─── MCP: league data, ratings and Biscuit fantasy for AI agents (/mcp) ───
from api import mcp_server as _mcp_server
_mcp_server.mount(app)

# ─── Unified Saves / Experiments API (powers the React Saves Library) ───
from api.saves_api import router as _saves_router
app.include_router(_saves_router)

# ─── /app was the React workbench, retired 2026-11; send old links to /stats ───
_APP_REDIRECTS = {
    "league": "/stats/college/", "dynasty": "/stats/dynasty/", "pro": "/stats/pro/",
    "wvl": "/stats/wvl/", "international": "/stats/international/", "fiv": "/stats/international/",
    "saves": "/stats/saves", "my-team": "/stats/my-team/", "recruiting": "/stats/dynasty/",
    "game-sim": "/stats/game-sim", "compare": "/stats/compare", "export": "/stats/export",
    "dq": "/stats/college/",
}


@app.get("/app", include_in_schema=False)
@app.get("/app/{rest:path}", include_in_schema=False)
def _retired_app(rest: str = ""):
    return RedirectResponse(_APP_REDIRECTS.get(rest.split("/", 1)[0], "/stats/"), status_code=301)


TEAMS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "teams")

sessions: Dict[str, dict] = {}
pro_sessions: dict = {}
_pro_session_accessed: Dict[str, float] = {}
wvl_sessions: Dict[str, dict] = {}  # session_id → {"season": WVLMultiTierSeason, "dynasty": WVLDynasty}

SESSION_TTL_SECONDS = 4 * 3600   # 4 hours
SESSION_CLEANUP_INTERVAL = 600   # check every 10 minutes
MAX_SESSIONS = 50                # hard cap per session type

_sim_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="sim")
logger = logging.getLogger("viperball.api")

_league_configs: dict | None = None


def _get_league_configs() -> dict:
    global _league_configs
    if _league_configs is None:
        from engine.pro_league import ALL_LEAGUE_CONFIGS
        _league_configs = dict(ALL_LEAGUE_CONFIGS)
    return _league_configs


@app.get("/api/health")
def health_check():
    """Health check endpoint for Fly.io deployment monitoring.

    Avoids calling get_available_teams() which reads ~199 JSON files from disk,
    blocking the single uvicorn worker and causing request timeouts.
    """
    import resource
    mem_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "status": "ok",
        "build_sha": os.environ.get("VIPERBALL_BUILD_SHA", "unknown"),
        "sessions": len(sessions),
        "pro_sessions": len(pro_sessions),
        "wvl_sessions": len(wvl_sessions),
        "memory_mb": round(mem_kb / 1024, 1),
        "save_storage": _save_storage(),
        "recent_errors": list(_RECENT_ERRORS),
    }


def _save_storage():
    try:
        from engine.db import disk_status
        return disk_status()
    except Exception:
        return {}


async def _session_cleanup_loop():
    """Periodically evict sessions that have not been accessed within the TTL."""
    while True:
        await asyncio.sleep(SESSION_CLEANUP_INTERVAL)
        now = time.time()
        # CVL sessions
        # Evicting only frees memory: a season with a live save reopens
        # from it on its next visit. A session with a sim running stays.
        from api import sim_jobs
        expired = [sid for sid, s in sessions.items()
                   if now - s.get("last_accessed", s.get("created_at", 0)) > SESSION_TTL_SECONDS
                   and not sim_jobs.running(sid) and not s.get("_save_error")]
        for sid in expired:
            del sessions[sid]
        # Pro sessions
        expired_pro = [key for key, ts in _pro_session_accessed.items()
                       if now - ts > SESSION_TTL_SECONDS]
        for key in expired_pro:
            pro_sessions.pop(key, None)
            _pro_session_accessed.pop(key, None)
        # WVL sessions
        expired_wvl = [sid for sid, s in wvl_sessions.items()
                       if now - s.get("last_accessed", s.get("created_at", 0)) > SESSION_TTL_SECONDS]
        for sid in expired_wvl:
            del wvl_sessions[sid]
        total = len(expired) + len(expired_pro) + len(expired_wvl)
        if total:
            logger.info("Session cleanup: evicted %d cvl, %d pro, %d wvl",
                        len(expired), len(expired_pro), len(expired_wvl))


@app.on_event("startup")
async def _start_session_cleanup():
    asyncio.create_task(_session_cleanup_loop())


@app.on_event("startup")
async def _clear_heavy_history():
    """Old dynasty saves were copied into history on every write and filled
    the disk. Clear them in the background at start."""
    def _run():
        try:
            from engine.db import clear_heavy_history, clear_saved_games_once, compress_dynasty_copies
            # The owner asked for every old saved game on the server to be
            # deleted (2026-12-05). Runs once; a marker row stops it after.
            if not os.environ.get("PYTEST_CURRENT_TEST"):
                clear_saved_games_once()
            clear_heavy_history()
            # Dynasty copies were stored as plain JSON (about 50 MB each at
            # 344 programs) and filled the volume. Compress any left over.
            compress_dynasty_copies()
        except Exception:
            logging.getLogger("viperball").warning("Clearing save history failed", exc_info=True)
    asyncio.get_event_loop().run_in_executor(None, _run)


class SimulateRequest(BaseModel):
    home: str
    away: str
    seed: Optional[int] = None
    styles: Optional[Dict[str, str]] = None
    weather: str = "clear"


class SimulateManyRequest(BaseModel):
    home: str
    away: str
    count: int = 10
    seed: Optional[int] = None
    styles: Optional[Dict[str, str]] = None
    weather: str = "clear"


class DebugPlayRequest(BaseModel):
    style: str = "balanced"
    field_position: int = 40
    down: int = 2
    yards_to_go: int = 8


class CreateSeasonRequest(BaseModel):
    keep_play_by_play: bool = False
    # Bonus possession after an interception. Off by default.
    bonus_possessions: bool = False
    # 7th down flags, two a game. Off by default.
    seventh_down_flags: bool = False
    elects: bool = False
    name: str = "2026 CVL Season"
    games_per_team: int = 12
    playoff_size: int = 8
    bowl_count: int = 4
    human_teams: List[str] = []
    human_configs: Dict[str, Dict[str, str]] = {}
    playbooks: Dict[str, Dict[str, str]] = {}
    computer_playbooks: bool = False
    num_conferences: int = 10
    ai_seed: int = 0
    conferences: Optional[Dict[str, List[str]]] = None
    style_configs: Optional[Dict[str, Dict[str, str]]] = None
    history_years: int = 0
    pinned_matchups: Optional[List[List[str]]] = None  # [[home, away], ...]
    team_archetypes: Optional[Dict[str, str]] = None  # team_name -> archetype key
    rivalries: Optional[Dict[str, Dict[str, Optional[str]]]] = None
    # Give computer teams without a playbook a ready made or saved one.
    computer_playbooks: bool = False
    # Programs added for this season (engine/custom_programs.py make_spec fields).
    custom_programs: Optional[List[Dict[str, object]]] = None


class CreateDynastyRequest(BaseModel):
    dynasty_name: str = "My Viperball Dynasty"
    coach_name: str = "Coach"
    coach_team: str
    playbooks: Dict[str, str] = {}
    computer_playbooks: bool = False
    starting_year: int = 2026
    num_conferences: int = 10
    history_years: int = 0
    program_archetype: Optional[str] = None  # archetype for coach's team
    rivalries: Optional[Dict[str, Dict[str, Optional[str]]]] = None
    conferences: Optional[Dict[str, List[str]]] = None
    games_per_team: int = 12
    playoff_size: int = 8
    bowl_count: int = 4
    # Bonus possession after an interception, for every season. Off by default.
    bonus_possessions: bool = False
    # 7th down flags, two a game, for every season. Off by default.
    seventh_down_flags: bool = False
    elects: bool = False


class SimulateWeekRequest(BaseModel):
    week: Optional[int] = None


class SimulateThroughRequest(BaseModel):
    target_week: int


class DynastyStartSeasonRequest(BaseModel):
    keep_play_by_play: bool = False
    games_per_team: int = 12
    playoff_size: int = 8
    bowl_count: int = 4
    offense_style: str = "balanced"
    defense_style: str = "swarm"
    st_scheme: str = "aces"
    # The program's Delta schemes by unit (ppo, ppd, pko, pkd). None keeps
    # the schemes its staff picks (engine/delta_schemes.py).
    delta_schemes: Optional[Dict[str, str]] = None
    # Saved playbook IDs for the coach's program by side. None keeps the
    # current books; an empty value for a side drops that side's book.
    playbooks: Optional[Dict[str, str]] = None
    ai_seed: Optional[int] = None
    pinned_matchups: Optional[List[List[str]]] = None  # [[home, away], ...]
    program_archetype: Optional[str] = None  # archetype for human team
    rivalries: Optional[Dict[str, Dict[str, Optional[str]]]] = None
    # The season start form's "Let computer teams use playbooks" box.
    computer_playbooks: bool = False


class QuickGameRequest(BaseModel):
    home: str
    away: str
    home_offense: str = "balanced"
    home_defense: str = "swarm"
    home_st: str = "aces"
    away_offense: str = "balanced"
    away_defense: str = "swarm"
    away_st: str = "aces"
    weather: str = "clear"
    seed: Optional[int] = None


class NILAllocateRequest(BaseModel):
    # The general manager sets the pools (engine/nil_economy.py); these are
    # kept for old clients and ignored in a dynasty with a front office.
    recruiting_pool: float = 0.0
    portal_pool: float = 0.0
    retention_pool: float = 0.0

class NILDealRequest(BaseModel):
    pool: str
    player_id: str
    player_name: str
    amount: float

class PortalOfferRequest(BaseModel):
    entry_index: int
    nil_amount: float = 0.0

class PortalCommitRequest(BaseModel):
    entry_index: int

class SetRivalriesRequest(BaseModel):
    team: str
    conference_rival: Optional[str] = None
    non_conference_rival: Optional[str] = None

class SeasonPortalGenerateRequest(BaseModel):
    size: int = 40
    human_team: str = ""

class SeasonPortalCommitRequest(BaseModel):
    team_name: str
    entry_index: int

class ScoutRequest(BaseModel):
    recruit_index: int
    level: str = "basic"

class RecruitOfferRequest(BaseModel):
    recruit_index: int

class OffseasonStartRequest(BaseModel):
    pool_size: int = 1500


# ── My Team Roster Builder Request Models ──

class MyTeamInitRequest(BaseModel):
    """Initialize the roster builder for a human team."""
    team_name: str
    session_id: str = ""  # optional, will find active session if empty


class MyTeamRetainRequest(BaseModel):
    """Lock down an at-risk player with NIL retention money."""
    player_id: str
    amount: float


class MyTeamPortalBidRequest(BaseModel):
    """Place a bid on a portal player."""
    entry_index: int
    nil_amount: float


class MyTeamPortalAdvanceRequest(BaseModel):
    """Advance the portal clock to the next round."""
    pass


class MyTeamRecruitScoutRequest(BaseModel):
    """Scout a HS recruit."""
    recruit_id: str
    level: str = "basic"  # "basic" or "full"


class MyTeamRecruitOfferRequest(BaseModel):
    """Offer a scholarship + NIL to a HS recruit."""
    recruit_id: str
    nil_amount: float = 0.0


def _load_team(key: str):
    filepath = os.path.join(TEAMS_DIR, f"{key}.json")
    if not os.path.exists(filepath):
        cleaned = key.lower().replace(" ", "_").replace("-", "_")
        filepath = os.path.join(TEAMS_DIR, f"{cleaned}.json")
    return load_team_from_json(filepath)


_restore_locks: dict = {}
_restore_guard = threading.Lock()


def _restore_session(session_id: str) -> Optional[dict]:
    """Reopen a session from its live save (after a restart, an eviction,
    or on another device). Returns None if there is no save."""
    from engine import live_saves
    with _restore_guard:
        lock = _restore_locks.setdefault(session_id, threading.Lock())
    with lock:
        if session_id in sessions:
            return sessions[session_id]
        try:
            state = live_saves.load(session_id)
        except live_saves.SaveError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if state is None:
            return None
        sessions[session_id] = state
        logger.info("Reopened session %s from its live save", session_id)
        return state


def _announce_college_postseason(session: dict) -> None:
    """Finish selection before advancing to either postseason simulation."""
    season = session["season"]
    config = session.get("config", {})
    size = min(config.get("playoff_size", 8), len(season.teams))
    # A save already past bowl week keeps its existing bowls, even if empty.
    count = 0 if session.get("phase") == "playoffs_pending" else config.get("bowl_count", 4)
    season.announce_postseason(size, count)
    session["phase"] = ("bowls_pending" if any(not b.game.completed for b in season.bowl_games)
                        else "playoffs_pending")


def _get_session(session_id: str) -> dict:
    if session_id not in sessions and _restore_session(session_id) is None:
        raise HTTPException(status_code=404, detail="Session not found")
    session = sessions[session_id]
    session["last_accessed"] = time.time()
    # Migrate a save from before selection-day scheduling. In particular,
    # after bowls the legacy stored field must be used, not a fresh poll.
    season = session.get("season")
    if (isinstance(season, Season) and session.get("phase") in ("bowls_pending", "playoffs_pending")
            and not getattr(season, "_postseason_announced", False)
            and season.schedule and season.is_regular_season_complete()):
        with _restore_guard:
            lock = _restore_locks.setdefault(session_id, threading.Lock())
        with lock:
            if not getattr(season, "_postseason_announced", False):
                _announce_college_postseason(session)
                from engine import live_saves
                live_saves.save(session_id, session)
    return session


def _require_season(session: dict) -> Season:
    if session.get("season") is None:
        raise HTTPException(status_code=400, detail="No season created in this session")
    return session["season"]


def _require_dynasty(session: dict) -> Dynasty:
    if session.get("dynasty") is None:
        raise HTTPException(status_code=400, detail="No dynasty created in this session")
    return session["dynasty"]


def _ensure_hs_pipeline(dynasty):
    """The scouting board is a view of the saved HS competition."""
    from engine.college_feeder import ensure_college_feeder
    return ensure_college_feeder(dynasty)


def _serialize_team_record(rec: TeamRecord) -> dict:
    return {
        "team_name": rec.team_name,
        "wins": rec.wins,
        "losses": rec.losses,
        "points_for": round(rec.points_for, 1),
        "points_against": round(rec.points_against, 1),
        "conference": rec.conference,
        "games_played": rec.games_played,
        "win_percentage": round(rec.win_percentage, 4),
        "point_differential": round(rec.point_differential, 2),
        # Fan-friendly analytics
        "avg_team_rating": round(rec.avg_team_rating, 2),
        "avg_ppd": round(rec.avg_ppd, 2),
        "avg_conversion_pct": round(rec.avg_conversion_pct, 2),
        "avg_lateral_pct": round(rec.avg_lateral_pct, 2),
        "avg_explosive": round(rec.avg_explosive, 2),
        "avg_to_margin": round(rec.avg_to_margin, 2),
        "avg_start_position": round(rec.avg_start_position, 2),
        # Legacy aliases
        "avg_opi": round(rec.avg_opi, 2),
        "avg_territory": round(rec.avg_territory, 2),
        "avg_pressure": round(rec.avg_pressure, 2),
        "avg_chaos": round(rec.avg_chaos, 2),
        "avg_kicking": round(rec.avg_kicking, 2),
        "ties": getattr(rec, "ties", 0),
        "conf_wins": rec.conf_wins,
        "conf_losses": rec.conf_losses,
        "conf_ties": getattr(rec, "conf_ties", 0),
        "conf_win_percentage": round(rec.conf_win_percentage, 4),
        "avg_drive_quality": round(getattr(rec, 'avg_drive_quality', 0), 2),
        "avg_turnover_impact": round(getattr(rec, 'avg_turnover_impact', 0), 2),
        "offense_style": getattr(rec, 'offense_style', ''),
        "defense_style": getattr(rec, 'defense_style', ''),
        "dye": rec.dye_season_summary if hasattr(rec, 'dye_season_summary') else None,
        # Conversion-by-zone and delta analytics
        "season_5d_pct": round(rec.season_5d_pct, 1) if hasattr(rec, 'season_5d_pct') else 0.0,
        "season_5d_own_deep_pct": round(rec.season_5d_own_deep_pct, 1) if hasattr(rec, 'season_5d_own_deep_pct') else 0.0,
        "season_kill_pct": round(rec.season_kill_pct, 1) if hasattr(rec, 'season_kill_pct') else 0.0,
        "avg_delta_yds": round(rec.avg_delta_yds, 1) if hasattr(rec, 'avg_delta_yds') else 0.0,
        "conversion_by_zone": rec.season_conversion_by_zone if hasattr(rec, 'season_conversion_by_zone') else {},
        # KenPom-style efficiency metrics
        "kenpom": rec.kenpom_metrics() if hasattr(rec, 'kenpom_metrics') else {},
        # DTW (Deserve to Win) luck metrics
        "dtw": {
            "expected_wins": round(getattr(rec, 'dtw_expected_wins', 0.0), 1),
            "luck_differential": round(getattr(rec, 'dtw_luck_differential', 0.0), 1),
            "lucky_wins": getattr(rec, 'dtw_lucky_wins', 0),
            "unlucky_losses": getattr(rec, 'dtw_unlucky_losses', 0),
            "expected_win_pct": round(getattr(rec, 'dtw_expected_win_pct', 0.0), 3),
            "avg_pk_efficiency": round(getattr(rec, 'dtw_avg_pk_efficiency', 1.0), 2),
            "avg_mess_rate": round(getattr(rec, 'dtw_avg_mess_rate', 0.0), 1),
            "dtw_record": getattr(rec, 'dtw_record', "0.0-0.0"),
        },
    }


def _serialize_game(game: Game, include_full_result: bool = False) -> dict:
    d = {
        "week": game.week,
        "home_team": game.home_team,
        "away_team": game.away_team,
        "home_score": game.home_score,
        "away_score": game.away_score,
        "completed": game.completed,
        "is_conference_game": game.is_conference_game,
        "is_rivalry_game": getattr(game, 'is_rivalry_game', False),
        "is_fcs_game": getattr(game, 'is_fcs_game', False),
        "home_metrics": game.home_metrics if hasattr(game, 'home_metrics') else None,
        "away_metrics": game.away_metrics if hasattr(game, 'away_metrics') else None,
        "has_full_result": (game.has_full_result() if hasattr(game, 'has_full_result')
                            else bool(getattr(game, 'full_result', None))),
        # DTW (Deserve to Win)
        "home_dtw": getattr(game, 'home_dtw', None),
        "away_dtw": getattr(game, 'away_dtw', None),
        "dtw_upset": getattr(game, 'dtw_result', {}).get("upset") if getattr(game, 'dtw_result', None) else None,
        "dtw_deserved_winner": getattr(game, 'dtw_result', {}).get("deserved_winner") if getattr(game, 'dtw_result', None) else None,
        "dtw_result": getattr(game, 'dtw_result', None),
    }
    if include_full_result and getattr(game, 'full_result', None):
        d["full_result"] = game.full_result
    return d


def _serialize_poll(poll: WeeklyPoll, prestige_map: Optional[dict] = None) -> dict:
    rankings = []
    for r in poll.rankings:
        entry = {
            "rank": r.rank,
            "team_name": r.team_name,
            "record": r.record,
            "conference": r.conference,
            "poll_score": r.poll_score,
            "prev_rank": r.prev_rank,
            "rank_change": r.rank_change,
            "power_index": r.power_index,
            "quality_wins": r.quality_wins,
            "sos_rank": r.sos_rank,
            "bid_type": r.bid_type,
        }
        if prestige_map:
            entry["prestige"] = prestige_map.get(r.team_name)
        rankings.append(entry)
    return {"week": poll.week, "rankings": rankings, "regional_rankings": getattr(poll, "regional_rankings", {})}


def _serialize_standings(season: Season) -> list:
    sorted_standings = season.get_standings_sorted()
    return [_serialize_team_record(rec) for rec in sorted_standings]


def _serialize_schedule(season: Season) -> list:
    return [_serialize_game(g) for g in season.schedule]


def _serialize_season_status(session: dict) -> dict:
    season = session.get("season")
    if season is None:
        return {"phase": session.get("phase", "setup"), "season_active": False}

    total_games = len(season.schedule)
    games_played = sum(1 for g in season.schedule if g.completed)
    total_weeks = season.get_total_weeks()
    current_week = season.get_last_completed_week()
    next_week = season.get_next_unplayed_week()
    progress_pct = round(games_played / total_games * 100, 1) if total_games > 0 else 0.0

    return {
        "phase": session.get("phase", "setup"),
        "current_week": current_week,
        "next_week": next_week,
        "total_weeks": total_weeks,
        "games_played": games_played,
        "total_games": total_games,
        "progress_pct": progress_pct,
        "champion": season.champion,
        "name": season.name,
        "team_count": len(season.teams),
    }


def _unbanked_record(session: dict, team_name: str) -> tuple:
    """Wins and losses a team has this season that aren't in its coaches'
    career totals yet. Careers are only added up when a dynasty season is
    advanced, so pages add this to show a record that moves as games are
    played. A season already folded into the dynasty adds nothing."""
    season = session.get("season")
    if season is None:
        return 0, 0
    dynasty = session.get("dynasty")
    if dynasty is not None and any(s is season for s in dynasty.seasons.values()):
        return 0, 0
    rec = season.standings.get(team_name)
    if rec is None:
        return 0, 0
    return rec.wins, rec.losses


def _live_career(card_or_coach, session: dict, team_name: str) -> dict:
    w, l = _unbanked_record(session, team_name)
    wins = card_or_coach.career_wins + w
    losses = card_or_coach.career_losses + l
    return {"wins": wins, "losses": losses,
            "pct": wins / (wins + losses) if wins + losses else 0.0}


def _serialize_dynasty_status(session: dict) -> dict:
    dynasty = session.get("dynasty")
    if dynasty is None:
        return {"dynasty_active": False}

    coach = dynasty.coach
    team_count = len(dynasty.team_histories)
    seasons_played = len(dynasty.seasons)

    conf_dict = dynasty.get_conferences_dict() if dynasty.conferences else {}

    sr = {}
    for yr, rec in coach.season_records.items():
        sr[str(yr)] = {
            "wins": rec.get("wins", 0),
            "losses": rec.get("losses", 0),
            "points_for": rec.get("points_for", 0),
            "points_against": rec.get("points_against", 0),
            "playoff": rec.get("playoff", False),
            "champion": rec.get("champion", False),
        }

    # Count history years from team season_records (years before current_year
    # that exist in any team's history but aren't in dynasty.seasons)
    history_years = 0
    if dynasty.team_histories:
        sample_team = next(iter(dynasty.team_histories.values()))
        history_years = sum(
            1 for yr in sample_team.season_records if yr < dynasty.current_year and yr not in dynasty.seasons
        )

    return {
        "dynasty_name": dynasty.dynasty_name,
        "current_year": dynasty.current_year,
        "coach": {
            "name": coach.name,
            "team": coach.team_name,
            "career_wins": _live_career(coach, session, coach.team_name)["wins"],
            "career_losses": _live_career(coach, session, coach.team_name)["losses"],
            "win_percentage": round(_live_career(coach, session, coach.team_name)["pct"], 4),
            "championships": coach.championships,
            "playoff_appearances": coach.playoff_appearances,
            "playoff_wins": getattr(coach, "playoff_wins", 0),
            "conference_titles": getattr(coach, "conference_titles", 0),
            "bowl_wins": getattr(coach, "bowl_wins", 0),
            "bowl_appearances": getattr(coach, "bowl_appearances", 0),
            "years_coached": len(coach.years_coached),
            "years_experience": coach.years_experience,
            "season_records": sr,
        },
        "team_count": team_count,
        "seasons_played": seasons_played,
        "history_years": history_years,
        "phase": session.get("phase", "setup"),
        "conferences": conf_dict,
        "games_per_team": dynasty.games_per_team,
        "playoff_size": dynasty.playoff_size,
        "bowl_count": dynasty.bowl_count,
    }


_YEAR_ABBREV = {
    "Freshman": "Fr.", "Sophomore": "So.", "Junior": "Jr.",
    "Senior": "Sr.", "Graduate": "Gr.",
    "freshman": "Fr.", "sophomore": "So.", "junior": "Jr.",
    "senior": "Sr.", "graduate": "Gr.",
}


def _punting_fields(player) -> dict:
    from engine.punting import punter_profile
    prof = punter_profile(player)
    return {"punting": prof.rating, "punt_distance": prof.distance,
            "punt_placement": prof.placement, "punt_style": prof.style}


def _line_fields(player) -> dict:
    """Line play ratings (engine/front_ratings.py) and, for a lineman, her
    rush style."""
    from engine.front_ratings import front_kwargs, rush_style
    out = front_kwargs(player)
    out["rush_style"] = rush_style(player) if player.position == "Defensive Line" else ""
    return out


def _serialize_player(player) -> dict:
    year_full = getattr(player, "year", "")
    year_abbr = _YEAR_ABBREV.get(year_full, year_full[:2] + "." if year_full else "")
    redshirt = getattr(player, "redshirt", False)
    if redshirt:
        year_abbr = f"RS {year_abbr}"
    pos_tag = POSITION_TAGS.get(player.position, player.position[:2].upper() if player.position else "??")
    return {
        "name": player.name,
        "number": player.number,
        "position": pos_tag,
        "position_full": player.position,
        "archetype": player.archetype,
        "overall": player.overall,
        "speed": player.speed,
        "power": player.power,
        "agility": player.agility,
        "hands": player.hands,
        "awareness": player.awareness,
        "stamina": player.stamina,
        "work_rate": getattr(player, "work_rate_rating", 0),
        "kicking": player.kicking,
        "kick_power": player.kick_power,
        "kick_accuracy": player.kick_accuracy,
        **_punting_fields(player),
        "lateral_skill": player.lateral_skill,
        "tackling": player.tackling,
        **_line_fields(player),
        "year": year_full,
        "year_abbr": year_abbr,
        "redshirt": redshirt,
        "season_games_played": getattr(player, "season_games_played", 0),
        "height": getattr(player, "height", ""),
        "weight": getattr(player, "weight", 0),
        "hometown_city": getattr(player, "hometown_city", ""),
        "hometown_state": getattr(player, "hometown_state", ""),
        "hometown_country": getattr(player, "hometown_country", "USA"),
        "high_school": getattr(player, "high_school", ""),
        "nationality": getattr(player, "nationality", "American"),
        "potential": getattr(player, "potential", 3),
        "development": getattr(player, "development", "normal"),
        "career_awards": getattr(player, "career_awards", []),
        "career_seasons": getattr(player, "career_seasons", []),
        # ── Team Chemistry ───────────────────────────────────────────
        # Stable attrs + ranges + drift indicators + permanent flags.
        # Drift indicators come from the chemistry module; safe to call
        # with no recent_drift data (returns "stable").
        "chemistry": _serialize_player_chemistry(player),
    }


def _serialize_player_chemistry(player) -> dict:
    from engine.chemistry import drift_indicator
    return {
        "voice": getattr(player, "voice", 50),
        "voice_range": list(getattr(player, "voice_range", (25, 95))),
        "voice_indicator": drift_indicator(player, "voice"),
        "glue": getattr(player, "glue", 50),
        "glue_range": list(getattr(player, "glue_range", (25, 95))),
        "glue_indicator": drift_indicator(player, "glue"),
        "pull": getattr(player, "pull", 50),
        "pull_range": list(getattr(player, "pull_range", (25, 95))),
        "pull_indicator": drift_indicator(player, "pull"),
        "reach": getattr(player, "reach", 60),
        "reach_range": list(getattr(player, "reach_range", (25, 95))),
        "reach_indicator": drift_indicator(player, "reach"),
        "drama_baseline": getattr(player, "drama_baseline", 35),
        "drama_baseline_range": list(getattr(player, "drama_baseline_range", (25, 95))),
        "drama_indicator": drift_indicator(player, "drama_baseline"),
        "drama_current": getattr(player, "drama_current", 0),
        "fit": getattr(player, "fit", 50),
        "fit_current": getattr(player, "fit_current", 50),
        "fit_range": list(getattr(player, "fit_range", (25, 95))),
        "head_current": getattr(player, "head_current", 50),
        "franchise": getattr(player, "franchise", False),
        "big_stage": getattr(player, "big_stage", False),
        "baggage": getattr(player, "baggage", False),
        "seasons_with_team": getattr(player, "seasons_with_team", 0),
        "seasons_in_career": getattr(player, "seasons_in_career", 0),
    }


@app.get("/health")
def health():
    return {"status": "ok", "sessions_active": len(sessions)}


@app.get("/teams")
def list_teams():
    teams = get_available_teams()
    styles = get_available_styles()
    return {"teams": teams, "styles": styles}


@app.get("/styles")
def list_styles():
    offense_styles = {}
    for key, val in OFFENSE_STYLES.items():
        offense_styles[key] = {"label": val.get("label", key), "description": val.get("description", "")}
    defense_styles = {}
    for key, val in DEFENSE_STYLES.items():
        defense_styles[key] = {"label": val.get("label", key), "description": val.get("description", "")}
    st_schemes = {}
    for key, val in ST_SCHEMES.items():
        st_schemes[key] = {"label": val.get("label", key), "description": val.get("description", "")}
    return {"offense_styles": offense_styles, "defense_styles": defense_styles, "st_schemes": st_schemes}


@app.get("/weather-conditions")
def list_weather():
    conditions = []
    for key, val in WEATHER_CONDITIONS.items():
        conditions.append({"key": key, "label": val.get("label", key), "description": val.get("description", "")})
    return {"conditions": conditions}


@app.get("/conference-defaults")
def conference_defaults():
    from engine.geography import get_geographic_conference_defaults
    teams = load_teams_from_directory(TEAMS_DIR)
    team_names = list(teams.keys())
    defaults = get_geographic_conference_defaults(TEAMS_DIR, team_names, 10)
    return {"conferences": defaults}


@app.get("/non-conference-opponents")
def non_conference_opponents(
    team: str = Query(..., description="Team name to get opponents for"),
    conferences: Optional[str] = Query(None, description="JSON-encoded conference dict"),
    num_conferences: int = Query(10, description="Number of conferences if no explicit dict"),
):
    """Get available non-conference opponents for a team, grouped by prestige tier."""
    from engine.geography import get_geographic_conference_defaults
    all_teams = load_teams_from_directory(TEAMS_DIR)
    team_names = sorted(all_teams.keys())

    if team not in all_teams:
        raise HTTPException(status_code=404, detail=f"Team '{team}' not found")

    if conferences:
        import json as _json
        try:
            conf_dict = _json.loads(conferences)
        except Exception:
            conf_dict = get_geographic_conference_defaults(TEAMS_DIR, team_names, num_conferences)
    else:
        conf_dict = get_geographic_conference_defaults(TEAMS_DIR, team_names, num_conferences)

    team_conf_map = {}
    for conf_name, conf_teams in conf_dict.items():
        for t in conf_teams:
            team_conf_map[t] = conf_name

    opponents = get_available_non_conference_opponents(
        team_name=team,
        all_teams=all_teams,
        conferences=conf_dict,
        team_conferences=team_conf_map,
    )

    my_conf = team_conf_map.get(team, "")
    my_conf_size = 0
    for conf_name, conf_teams in conf_dict.items():
        if team in conf_teams:
            my_conf_size = len(conf_teams)
            break

    return {
        "team": team,
        "conference": my_conf,
        "conference_size": my_conf_size,
        "opponents": opponents,
        "total_opponents": len(opponents),
    }


@app.get("/non-conference-slots")
def non_conference_slots_endpoint(
    games_per_team: int = Query(12),
    conference_size: int = Query(12),
):
    """Calculate how many non-conference slots a team has given league settings."""
    slots = get_non_conference_slots(games_per_team, conference_size)
    conf_games = min(conference_size - 1, MAX_CONFERENCE_GAMES)
    return {
        "non_conference_slots": slots,
        "conference_games": conf_games,
        "total_games": games_per_team,
        "max_conference_games": MAX_CONFERENCE_GAMES,
    }


@app.get("/program-archetypes")
def program_archetypes():
    """List all available program archetypes with descriptions."""
    from scripts.generate_rosters import PROGRAM_ARCHETYPES
    return {
        "archetypes": {
            key: {
                "label": data["label"],
                "description": data["description"],
                "prestige_range": data["prestige_range"],
            }
            for key, data in PROGRAM_ARCHETYPES.items()
        }
    }


@app.get("/bowl-tiers")
def bowl_tiers():
    return {"tiers": BOWL_TIERS}


@app.post("/simulate")
async def simulate(req: SimulateRequest):
    try:
        home_team = _load_team(req.home)
        away_team = _load_team(req.away)
    except (FileNotFoundError, OSError):
        raise HTTPException(status_code=400, detail=f"Unknown team: {req.home!r} or {req.away!r}")
    engine = ViperballEngine(home_team, away_team, seed=req.seed, style_overrides=req.styles, weather=req.weather)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(_sim_executor, engine.simulate_game)
    return result


@app.post("/simulate_many")
async def simulate_many(req: SimulateManyRequest):
    def _do_sim():
        results = []
        for i in range(req.count):
            home_team = _load_team(req.home)
            away_team = _load_team(req.away)
            game_seed = (req.seed + i) if req.seed is not None else None
            engine = ViperballEngine(home_team, away_team, seed=game_seed, style_overrides=req.styles, weather=req.weather)
            result = engine.simulate_game()
            results.append(result)
        return results

    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(_sim_executor, _do_sim)

    home_scores = [r["final_score"]["home"]["score"] for r in results]
    away_scores = [r["final_score"]["away"]["score"] for r in results]
    home_wins = sum(1 for h, a in zip(home_scores, away_scores) if h > a)
    away_wins = sum(1 for h, a in zip(home_scores, away_scores) if a > h)
    ties = req.count - home_wins - away_wins

    home_yards = [r["stats"]["home"]["total_yards"] for r in results]
    away_yards = [r["stats"]["away"]["total_yards"] for r in results]
    home_tds = [r["stats"]["home"]["touchdowns"] for r in results]
    away_tds = [r["stats"]["away"]["touchdowns"] for r in results]
    home_fumbles = [r["stats"]["home"]["fumbles_lost"] for r in results]
    away_fumbles = [r["stats"]["away"]["fumbles_lost"] for r in results]
    home_fatigue = [r["stats"]["home"]["avg_fatigue"] for r in results]
    away_fatigue = [r["stats"]["away"]["avg_fatigue"] for r in results]

    summary = {
        "games_played": req.count,
        "home_team": results[0]["final_score"]["home"]["team"],
        "away_team": results[0]["final_score"]["away"]["team"],
        "record": {"home_wins": home_wins, "away_wins": away_wins, "ties": ties},
        "averages": {
            "home_score": round(sum(home_scores) / req.count, 1),
            "away_score": round(sum(away_scores) / req.count, 1),
            "home_yards": round(sum(home_yards) / req.count, 1),
            "away_yards": round(sum(away_yards) / req.count, 1),
            "home_tds": round(sum(home_tds) / req.count, 2),
            "away_tds": round(sum(away_tds) / req.count, 2),
            "home_fumbles": round(sum(home_fumbles) / req.count, 2),
            "away_fumbles": round(sum(away_fumbles) / req.count, 2),
            "home_fatigue": round(sum(home_fatigue) / req.count, 1),
            "away_fatigue": round(sum(away_fatigue) / req.count, 1),
        },
        "score_distribution": {
            "home_scores": home_scores,
            "away_scores": away_scores,
        },
    }

    return summary


# ═══════════════════════════════════════════════════════════════
# WVL — Career League (the destination for CVL graduates)
# ═══════════════════════════════════════════════════════════════
# WVL's only purpose for the owner is to let CVL (college) graduates
# CONTINUE their careers: the same PlayerCards are imported and their
# careers persist, season after season, simulated game-by-game with the
# real engine. State is durably persisted (save_blob), so leagues survive
# restarts/deploys; wvl_sessions is just an in-memory cache.
def _cache_wvl(league):
    wvl_sessions[league.league_id] = {"league": league, "last_accessed": time.time()}


def _get_career_league(league_id: str):
    """Load a career league from the in-memory cache, falling back to the DB."""
    from engine.wvl_career import load_league
    cached = wvl_sessions.get(league_id)
    if cached and cached.get("league") is not None:
        cached["last_accessed"] = time.time()
        return cached["league"]
    league = load_league(league_id)
    if league is None:
        raise HTTPException(status_code=404, detail="WVL career league not found")
    _cache_wvl(league)
    return league


@app.post("/api/wvl/new")
def wvl_new(year: int = 2027):
    """Create a fresh WVL career league, importing any available CVL graduates."""
    from engine.wvl_career import create_league
    try:
        league = create_league(year=year)
    except Exception as exc:
        logger.exception("WVL career league creation failed")
        raise HTTPException(status_code=400, detail=f"Could not create league: {exc}")
    _cache_wvl(league)
    return {"league_id": league.league_id, "session_id": league.league_id, "status": league.status()}


@app.get("/api/wvl/active")
def wvl_active():
    """List persisted career leagues (loaded from the DB)."""
    from engine.wvl_career import list_leagues, load_league
    out = []
    for meta in list_leagues():
        key = meta.get("save_key")
        if not key:
            continue
        try:
            league = _get_career_league(key)
        except HTTPException:
            league = load_league(key)
        if league is None:
            continue
        out.append({"league_id": key, "session_id": key, "status": league.status()})
    return {"sessions": out}


@app.get("/api/wvl/graduate-pools")
def wvl_graduate_pools():
    """Show CVL graduate classes available to import (unconsumed bridge pools)."""
    from engine.db import load_graduating_pools
    pools = load_graduating_pools(unconsumed_only=True)
    return {
        "pools": [
            {
                "save_key": p.get("save_key"),
                "dynasty": p.get("source_dynasty"),
                "year": p.get("source_year"),
                "player_count": p.get("player_count", len(p.get("players", []))),
            }
            for p in pools
        ]
    }


@app.get("/api/wvl/{league_id}/status")
def wvl_status(league_id: str):
    return _get_career_league(league_id).status()


@app.get("/api/wvl/{league_id}/standings")
def wvl_standings(league_id: str):
    return {"standings": _get_career_league(league_id).standings_table()}


@app.get("/api/wvl/{league_id}/schedule")
def wvl_schedule(league_id: str):
    return {"weeks": _get_career_league(league_id).schedule_view()}


@app.get("/api/wvl/{league_id}/players")
def wvl_players(league_id: str, include_retired: bool = True):
    return {"players": _get_career_league(league_id).players_view(include_retired=include_retired)}


@app.get("/api/wvl/{league_id}/leaders")
def wvl_leaders(league_id: str):
    return _get_career_league(league_id).leaders()


@app.get("/api/wvl/{league_id}/history")
def wvl_history(league_id: str):
    return {"history": _get_career_league(league_id).history}


@app.get("/api/wvl/{league_id}/player/{player_id}")
def wvl_player(league_id: str, player_id: str):
    detail = _get_career_league(league_id).player_detail(player_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Player not found in this league")
    return detail


@app.get("/api/wvl/{league_id}/roster/{club_key}")
def wvl_roster(league_id: str, club_key: str):
    return _get_career_league(league_id).roster_view(club_key)


@app.post("/api/wvl/{league_id}/sim-week")
def wvl_sim_week(league_id: str):
    league = _get_career_league(league_id)
    try:
        res = league.sim_week()
    except Exception as exc:
        logger.exception("WVL sim-week failed")
        raise HTTPException(status_code=400, detail=f"Sim failed: {exc}")
    league.save()
    return {"result": res, "status": league.status()}


@app.post("/api/wvl/{league_id}/sim-all")
def wvl_sim_all(league_id: str):
    league = _get_career_league(league_id)
    try:
        res = league.sim_all()
    except Exception as exc:
        logger.exception("WVL sim-all failed")
        raise HTTPException(status_code=400, detail=f"Sim failed: {exc}")
    league.save()
    return {"result": res, "status": league.status()}


@app.post("/api/wvl/{league_id}/advance-season")
def wvl_advance_season(league_id: str):
    """Close the season, age/retire players, import the next CVL class."""
    league = _get_career_league(league_id)
    try:
        res = league.advance_season()
    except Exception as exc:
        logger.exception("WVL advance-season failed")
        raise HTTPException(status_code=400, detail=f"Advance failed: {exc}")
    league.save()
    return {"result": res, "status": league.status()}


@app.post("/api/wvl/{league_id}/import-graduates")
def wvl_import_graduates(league_id: str):
    """Manually pull any newly-available CVL graduate pools into the league."""
    league = _get_career_league(league_id)
    res = league.import_graduates(consume=True)
    league.setup_season()
    league.save()
    return {"result": res, "status": league.status()}


@app.post("/debug/play")
def debug_play(req: DebugPlayRequest):
    teams = get_available_teams()
    if not teams:
        return {"error": "No teams available"}
    home_team = _load_team(teams[0]["key"])
    away_team = _load_team(teams[1]["key"] if len(teams) > 1 else teams[0]["key"])
    engine = ViperballEngine(home_team, away_team, seed=None)
    result = engine.simulate_single_play(
        style=req.style,
        field_position=req.field_position,
        down=req.down,
        yards_to_go=req.yards_to_go,
    )
    return result


def _persist_box_scores(session_id: str, games):
    """Save full_result data for completed games to the database.

    Called after simulation endpoints so box scores survive server restarts.
    Runs synchronously (SQLite writes are fast) and is safe to call with
    games that have no full_result — they are skipped.
    """
    try:
        from engine.db import save_box_scores_bulk
        save_box_scores_bulk(session_id, games)
    except Exception:
        logger.debug("Box score persistence skipped (db unavailable)", exc_info=True)
    # Settle Biscuit bets on these games while their full results are in memory.
    try:
        from engine.dq_service import settle_session
        settle_session(session_id, sessions.get(session_id))
    except Exception:
        logger.debug("Biscuit settlement skipped", exc_info=True)
    # Also upsert a durable, reloadable college save so experiments survive
    # restarts/deploys and appear in the Saves Library.
    _autosave_college(session_id)


@app.post("/sessions")
def create_session():
    # Evict oldest session if at capacity
    from api import sim_jobs
    idle = [sid for sid, sess in sessions.items()
            if not sim_jobs.running(sid) and not sess.get("_save_error")]
    if len(sessions) >= MAX_SESSIONS and idle:
        oldest_sid = min(idle, key=lambda s: sessions[s].get("last_accessed", sessions[s].get("created_at", 0)))
        del sessions[oldest_sid]
        # The live save and its box scores stay, so the season can reopen.
        logger.info("Evicted oldest session %s from memory (cap=%d)", oldest_sid, MAX_SESSIONS)

    session_id = str(uuid.uuid4())
    now = time.time()
    sessions[session_id] = {
        "season": None,
        "dynasty": None,
        "injury_tracker": None,
        "dq_manager": None,
        "phase": "setup",
        "config": {},
        "created_at": now,
        "last_accessed": now,
    }
    # Sweep box_scores from any prior session that didn't go through the
    # explicit delete/evict paths (e.g. a process restart).
    try:
        from engine.db import prune_orphan_box_scores
        prune_orphan_box_scores(sessions.keys())
    except Exception:
        logger.debug("box_score prune skipped", exc_info=True)
    return {"session_id": session_id, "created_at": now}


@app.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    del sessions[session_id]
    # Clean up persisted box scores and the live save for this session
    try:
        from engine.db import delete_box_scores_for_session
        from engine import live_saves
        delete_box_scores_for_session(session_id)
        live_saves.delete(session_id)
    except Exception:
        pass
    return {"deleted": True}


@app.get("/sessions/{session_id}")
def get_session(session_id: str):
    session = _get_session(session_id)
    result = {
        "session_id": session_id,
        "phase": session["phase"],
        "created_at": session["created_at"],
        "has_season": session["season"] is not None,
        "has_dynasty": session["dynasty"] is not None,
        "has_dq": session.get("dq_manager") is not None,
    }
    if session["season"] is not None:
        result["season_status"] = _serialize_season_status(session)
    if session["dynasty"] is not None:
        result["dynasty_status"] = _serialize_dynasty_status(session)
    return result


@app.post("/sessions/{session_id}/season")
def create_season_endpoint(session_id: str, req: CreateSeasonRequest):
    from engine.geography import get_geographic_conference_defaults
    from engine.injuries import InjuryTracker
    from engine.draftyqueenz import DraftyQueenzManager
    from engine.transfer_portal import estimate_prestige_from_roster, generate_quick_portal
    session = _get_session(session_id)

    teams, team_states = load_teams_with_states(
        TEAMS_DIR, fresh=True,
        team_archetypes=req.team_archetypes,
    )
    team_names = list(teams.keys())

    if req.conferences:
        conferences = req.conferences
    else:
        conferences = get_geographic_conference_defaults(TEAMS_DIR, team_names, req.num_conferences)

    if req.style_configs:
        style_configs = req.style_configs
    else:
        ai_configs = auto_assign_all_teams(
            TEAMS_DIR,
            human_teams=req.human_teams,
            human_configs=req.human_configs,
            seed=req.ai_seed if req.ai_seed else None,
        )

        style_configs = {}
        for tname in teams:
            style_configs[tname] = dict(ai_configs.get(
                tname, {"offense_style": "balanced", "defense_style": "swarm", "st_scheme": "aces"}
            ))

    # Programs added for this season: built from their starting level and home
    # state, placed in their conference, run by the computer.
    custom_specs = []
    if req.custom_programs:
        from engine.custom_programs import make_spec, build_team as _build_custom
        conferences = {c: list(m) for c, m in conferences.items()}
        for raw in req.custom_programs:
            try:
                spec = make_spec(**{k: raw.get(k) for k in (
                    "team_name", "conference", "abbreviation", "mascot", "city", "state",
                    "program_archetype", "prestige", "colors") if raw.get(k) is not None})
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            if spec["team_name"] in teams:
                raise HTTPException(status_code=400, detail=f"'{spec['team_name']}' already exists")
            team = _build_custom(spec)
            teams[spec["team_name"]] = team
            team_states[spec["team_name"]] = team.state
            conferences.setdefault(spec["conference"], []).append(spec["team_name"])
            style_configs[spec["team_name"]] = dict((req.human_configs or {}).get(spec["team_name"]) or {
                "offense_style": "balanced", "defense_style": "swarm", "st_scheme": "aces"})
            custom_specs.append(spec)

    from engine.custom_playbooks import apply_schools, assign_computer_books, library_snapshot, resolve_choices
    try:
        if set(req.playbooks) - (set(req.human_teams) & teams.keys()):
            raise ValueError("Choose playbooks only for your teams.")
        assignments = {team: resolve_choices(books) for team, books in req.playbooks.items()}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    apply_schools(style_configs, assignments)

    pinned = None
    if req.pinned_matchups:
        pinned = [(pair[0], pair[1]) for pair in req.pinned_matchups if len(pair) == 2]

    rivalries_dict = auto_assign_rivalries(
        conferences=conferences,
        team_states=team_states,
        human_team=req.human_teams[0] if req.human_teams else None,
        existing_rivalries=req.rivalries,
    )

    coaching_staffs = load_coaching_staffs_from_directory(TEAMS_DIR)
    if custom_specs:
        from engine.coaching import generate_coaching_staff
        staff_rng = random.Random(req.ai_seed or stable_hash(session_id))
        for spec in custom_specs:
            coaching_staffs[spec["team_name"]] = generate_coaching_staff(
                team_name=spec["team_name"], prestige=spec["prestige"], rng=staff_rng,
                all_team_names=list(teams.keys()),
            )

    if req.computer_playbooks:
        excluded = set(req.human_teams) | (teams.keys() - coaching_staffs.keys())
        assignments.update(assign_computer_books(
            library_snapshot(), teams, style_configs, excluded, req.ai_seed or stable_hash(session_id),
        ))

    season = create_season(
        req.name,
        teams,
        style_configs,
        conferences=conferences,
        games_per_team=req.games_per_team,
        team_states=team_states,
        pinned_matchups=pinned,
        rivalries=rivalries_dict,
        coaching_staffs=coaching_staffs,
    )

    season.playbook_assignments = assignments
    season.keep_play_by_play = req.keep_play_by_play
    season.bonus_possessions = bool(req.bonus_possessions)
    season.seventh_down_flags = bool(req.seventh_down_flags)
    season.elects = bool(req.elects)
    season.custom_programs = custom_specs

    history_results = []
    history_years = max(0, min(100, req.history_years))
    if history_years > 0:
        raw_history = generate_history(
            teams=teams,
            conferences=conferences,
            num_years=history_years,
            games_per_team=req.games_per_team,
            playoff_size=req.playoff_size,
            base_seed=req.ai_seed if req.ai_seed else 42,
        )
        # Strip internal fields (not JSON-serializable / not needed by clients)
        history_results = [
            {k: v for k, v in entry.items() if not k.startswith("_")}
            for entry in raw_history
        ]

    session["season"] = season
    session["human_teams"] = req.human_teams or []
    season.human_teams = list(req.human_teams or [])
    has_human = bool(req.human_teams)
    session["phase"] = "portal" if has_human else "regular"
    session["config"] = {
        "playoff_size": req.playoff_size,
        "bowl_count": req.bowl_count,
        "games_per_team": req.games_per_team,
    }
    session["injury_tracker"] = InjuryTracker()
    inj_seed = req.ai_seed if req.ai_seed else stable_hash(req.name) % 999999
    session["injury_tracker"].seed(inj_seed)
    season.injury_tracker = session["injury_tracker"]
    session["dq_manager"] = DraftyQueenzManager(
        manager_name=req.human_teams[0] if req.human_teams else "Coach",
        season_year=2026,
    )
    session["history"] = history_results

    if has_human:
        ht = req.human_teams[0]
        prestige = 0
        if ht in season.teams:
            prestige = estimate_prestige_from_roster(season.teams[ht].players)
        rng = random.Random()
        portal = generate_quick_portal(
            team_names=list(season.teams.keys()), year=2027,
            size=40, prestige=prestige, rng=rng,
        )
        session["quick_portal"] = portal
        session["portal_human_team"] = ht

    # Coaching staffs are already on season.coaching_staffs (loaded from JSON).
    # Store a session reference so the human can browse/swap via the coaching
    # portal endpoints before starting the season.
    session["coaching_staffs"] = season.coaching_staffs

    from engine import live_saves
    live_saves.save(session_id, session)

    result = _serialize_season_status(session)
    if history_results:
        result["history"] = history_results
    return result


@app.post("/sessions/{session_id}/season/simulate-week")
async def simulate_week(session_id: str, req: SimulateWeekRequest):
    session = _get_session(session_id)
    season = _require_season(session)

    if session["phase"] not in ("regular",):
        raise HTTPException(status_code=400, detail=f"Cannot simulate week in phase '{session['phase']}'")

    week = req.week
    # DraftyQueenz is a read-only overlay — it no longer feeds boosts into the sim.
    dq_boosts = None

    loop = asyncio.get_event_loop()
    games = await loop.run_in_executor(
        _sim_executor,
        lambda: season.simulate_week(week=week, dq_team_boosts=dq_boosts),
    )

    if season.is_regular_season_complete():
        _announce_college_postseason(session)

    if not games:
        if season.is_regular_season_complete():
            from engine import live_saves
            live_saves.save(session_id, session)
        return {"week": week, "games": [], "message": "No games to simulate",
                "phase": session["phase"], "season_complete": season.is_regular_season_complete()}

    actual_week = games[0].week

    _persist_box_scores(session_id, games)
    if season.is_regular_season_complete():
        from engine import live_saves
        live_saves.save(session_id, session)

    return {
        "week": actual_week,
        "games": [_serialize_game(g) for g in games],
        "games_count": len(games),
        "season_complete": season.is_regular_season_complete(),
        "phase": session["phase"],
        "engine": "full",
    }


@app.post("/sessions/{session_id}/season/simulate-through")
async def simulate_through(session_id: str, req: SimulateThroughRequest):
    session = _get_session(session_id)
    season = _require_season(session)

    if session["phase"] not in ("regular",):
        raise HTTPException(status_code=400, detail=f"Cannot simulate in phase '{session['phase']}'")

    loop = asyncio.get_event_loop()
    all_games = await loop.run_in_executor(
        _sim_executor,
        lambda: season.simulate_through_week(req.target_week),
    )

    if season.is_regular_season_complete():
        _announce_college_postseason(session)
    _persist_box_scores(session_id, all_games)
    if season.is_regular_season_complete():
        from engine import live_saves
        live_saves.save(session_id, session)

    return {
        "games": [_serialize_game(g) for g in all_games],
        "games_count": len(all_games),
        "season_complete": season.is_regular_season_complete(),
        "phase": session["phase"],
        "engine": "full",
    }


class SimulateRestRequest(BaseModel):
    pass


@app.post("/sessions/{session_id}/season/simulate-rest")
async def simulate_rest(session_id: str, req: SimulateRestRequest = SimulateRestRequest()):
    session = _get_session(session_id)
    season = _require_season(session)

    if session["phase"] not in ("regular",):
        raise HTTPException(status_code=400, detail=f"Cannot simulate rest in phase '{session['phase']}'")

    def _do_sim():
        games_before = sum(1 for g in season.schedule if g.completed)
        season.simulate_season(generate_polls=True)
        return sum(1 for g in season.schedule if g.completed) - games_before

    loop = asyncio.get_event_loop()
    games_simulated = await loop.run_in_executor(_sim_executor, _do_sim)

    if season.is_regular_season_complete():
        _announce_college_postseason(session)
    _persist_box_scores(session_id, season.schedule)
    if season.is_regular_season_complete():
        from engine import live_saves
        live_saves.save(session_id, session)

    return {
        "games_simulated": games_simulated,
        "total_games": len(season.schedule),
        "phase": session["phase"],
        "status": _serialize_season_status(session),
        "engine": "full",
    }


@app.post("/sessions/{session_id}/season/bowls")
async def run_bowls(session_id: str):
    session = _get_session(session_id)
    season = _require_season(session)

    if session["phase"] not in ("bowls_pending",):
        raise HTTPException(status_code=400, detail=f"Cannot run bowls in phase '{session['phase']}'")

    bowl_count = session["config"].get("bowl_count", 4)
    playoff_size = session["config"].get("playoff_size", 8)

    loop = asyncio.get_event_loop()
    await loop.run_in_executor(
        _sim_executor,
        lambda: season.simulate_bowls(bowl_count=bowl_count, playoff_size=playoff_size),
    )

    session["phase"] = "playoffs_pending"
    _persist_box_scores(session_id, [bg.game for bg in season.bowl_games])
    from engine import live_saves
    live_saves.save(session_id, session)

    bowl_results = []
    for bg in season.bowl_games:
        bowl_results.append({
            "name": bg.name,
            "tier": bg.tier,
            "game": _serialize_game(bg.game),
            "team_1_seed": bg.team_1_seed,
            "team_2_seed": bg.team_2_seed,
            "team_1_record": bg.team_1_record,
            "team_2_record": bg.team_2_record,
        })

    return {"bowl_results": bowl_results, "phase": session["phase"]}


@app.post("/sessions/{session_id}/season/playoffs")
async def run_playoffs(session_id: str):
    session = _get_session(session_id)
    season = _require_season(session)

    if session["phase"] not in ("playoffs_pending",):
        raise HTTPException(status_code=400, detail=f"Cannot run playoffs in phase '{session['phase']}'")

    playoff_size = session["config"].get("playoff_size", 8)
    effective_size = min(playoff_size, len(season.teams))
    if effective_size < 4:
        raise HTTPException(status_code=400, detail="Not enough teams for playoffs")

    loop = asyncio.get_event_loop()
    await loop.run_in_executor(
        _sim_executor,
        lambda: season.simulate_playoff(num_teams=effective_size),
    )

    session["phase"] = "complete"
    _finalized_college_honors(session)
    _persist_box_scores(session_id, season.playoff_bracket)
    from engine import live_saves
    live_saves.save(session_id, session)

    bracket = [_serialize_game(g) for g in season.playoff_bracket]
    return {
        "champion": season.champion,
        "bracket": bracket,
        "phase": session["phase"],
    }


@app.get("/api/sessions/college")
def list_college_sessions():
    """Active in-memory college seasons — the React League Hub's picker.

    College seasons live in memory (only box scores / archives persist), so
    this lists what's currently loaded and playable, newest first.
    """
    out = []
    for sid, sess in sessions.items():
        season = sess.get("season")
        if season is None:
            continue
        try:
            out.append({
                "session_id": sid,
                "name": getattr(season, "name", "Season"),
                "phase": sess.get("phase", "setup"),
                "current_week": season.get_last_completed_week(),
                "total_weeks": season.get_total_weeks(),
                "team_count": len(season.teams),
                "champion": season.champion,
                "human_teams": sess.get("human_teams", []),
                "created_at": sess.get("created_at", 0),
            })
        except Exception:
            continue
    out.sort(key=lambda s: s.get("created_at", 0), reverse=True)
    return {"sessions": out}


@app.get("/sessions/{session_id}/season/status")
def season_status(session_id: str):
    session = _get_session(session_id)
    _require_season(session)
    return _serialize_season_status(session)


@app.get("/sessions/{session_id}/season/history")
def season_history(session_id: str):
    session = _get_session(session_id)
    _require_season(session)
    return {"history": session.get("history", [])}


@app.get("/sessions/{session_id}/season/standings")
def season_standings(session_id: str):
    session = _get_session(session_id)
    season = _require_season(session)
    return {"standings": _serialize_standings(season)}


@app.get("/sessions/{session_id}/season/dtw")
def season_dtw(session_id: str, team: Optional[str] = Query(None),
               sort_by: str = Query("luck_differential")):
    """Deserve to Win — season luck rankings.

    Shows which teams have been lucky or unlucky based on delta-adjusted
    performance quality.  The DTW model strips out the DYE system's
    distortions to reveal who truly played better in each game.

    Query params:
      team:    Filter to a single team's DTW game log
      sort_by: luck_differential (default), expected_wins, lucky_wins,
               unlucky_losses, avg_pk_efficiency, avg_mess_rate
    """
    from engine.dtw import (calculate_game_dtw, calculate_season_luck,
                            get_luck_rankings, calculate_model_accuracy,
                            get_extreme_teams, get_team_dtw_log,
                            generate_dtw_headline)

    session = _get_session(session_id)
    season = _require_season(session)

    # Collect DTW results from all completed games
    game_dtw_results = []
    for game in season.schedule:
        if game.completed and getattr(game, 'dtw_result', None):
            game_dtw_results.append(game.dtw_result)

    if not game_dtw_results:
        return {"error": "No completed games with DTW data yet."}

    if team:
        game_log = get_team_dtw_log(game_dtw_results, team)
        team_luck = calculate_season_luck(game_dtw_results).get(team, {})
        return {
            "team": team,
            "luck": team_luck,
            "game_log": game_log,
        }

    rankings = get_luck_rankings(game_dtw_results, sort_by=sort_by)
    accuracy = calculate_model_accuracy(game_dtw_results)
    extremes = get_extreme_teams(game_dtw_results)

    return {
        "rankings": rankings,
        "model_accuracy": accuracy,
        "extremes": extremes,
        "games_analyzed": len(game_dtw_results),
    }


@app.get("/sessions/{session_id}/season/dtw/game/{week}")
def season_dtw_game(session_id: str, week: int,
                    home: Optional[str] = Query(None)):
    """DTW detail for a specific game by week (and optionally home team)."""
    from engine.dtw import generate_dtw_headline

    session = _get_session(session_id)
    season = _require_season(session)

    for game in season.schedule:
        if game.week == week and game.completed:
            if home and game.home_team != home:
                continue
            dtw = getattr(game, 'dtw_result', None)
            if dtw:
                return {
                    "game": _serialize_game(game),
                    "dtw": dtw,
                    "headline": generate_dtw_headline(dtw),
                }
    return {"error": f"No completed game found for week {week}"}


@app.get("/sessions/{session_id}/season/injuries")
def season_injuries(session_id: str, team: Optional[str] = Query(None)):
    session = _get_session(session_id)
    season = _require_season(session)
    tracker = session.get("injury_tracker")
    if tracker is None:
        return {"active": [], "season_log": [], "counts": {}}

    current_week = season.get_last_completed_week()
    if team:
        active = tracker.get_active_injuries(team, current_week)
        active_list = [inj.to_dict() for inj in active]
        team_log = [inj.to_dict() for inj in tracker.season_log if inj.team_name == team]
        penalties = tracker.get_team_injury_penalties(team, current_week)
        return {"active": active_list, "season_log": team_log, "penalties": penalties}
    else:
        all_active = []
        for team_name in season.teams:
            for inj in tracker.get_active_injuries(team_name, current_week):
                all_active.append(inj.to_dict())
        counts = tracker.get_season_injury_counts()
        category_report = tracker.get_injury_report_by_category()
        return {
            "active": all_active,
            "season_log": [inj.to_dict() for inj in tracker.season_log],
            "counts": counts,
            "category_report": category_report,
        }


@app.get("/sessions/{session_id}/season/referees")
def season_referees(session_id: str, name: Optional[str] = Query(None)):
    """List all referees or get a specific referee's card."""
    session = _get_session(session_id)
    season = _require_season(session)
    pool = getattr(season, 'referee_pool', None)
    if pool is None:
        return {"referees": [], "total": 0}

    if name:
        card = pool.get_card(name)
        if card is None:
            return {"error": f"Referee '{name}' not found"}
        return {"referee": card.to_dict()}
    else:
        # Return all refs with game activity, sorted by games officiated
        active_refs = [c.to_dict() for c in pool.get_all_cards() if c.career_games > 0]
        return {
            "referees": active_refs,
            "total": len(pool.cards),
            "active": len(active_refs),
        }


@app.get("/sessions/{session_id}/season/roster/{team_name}")
def get_team_roster(session_id: str, team_name: str):
    session = _get_session(session_id)
    season = _require_season(session)
    team = season.teams.get(team_name)
    if not team:
        raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")

    dynasty = session.get("dynasty")
    prestige = None
    if dynasty and hasattr(dynasty, "team_prestige"):
        prestige = dynasty.team_prestige.get(team_name)

    tracker = session.get("injury_tracker")
    unavail = set()
    dtd = set()
    if tracker:
        current_week = _require_season(session).get_last_completed_week()
        unavail = tracker.get_unavailable_names(team_name, current_week)
        dtd = tracker.get_dtd_names(team_name, current_week)

    from engine.draftyqueenz import compute_depth_chart
    depth = compute_depth_chart(team.players, unavailable_names=unavail, dtd_names=dtd)
    depth_rank_map = {}
    depth_status_map = {}
    for pos, entries in depth.items():
        for p, rank, status in entries:
            pname = getattr(p, 'name', '')
            depth_rank_map[pname] = rank
            depth_status_map[pname] = status

    from engine.game_engine import preview_midfield_lines
    line_map = preview_midfield_lines(team, unavail)
    serialized = []
    for p in team.players:
        d = _serialize_player(p)
        d.update(line_map.get(p.name, {"line": None, "def_specialist": False}))
        d["depth_rank"] = depth_rank_map.get(p.name, 99)
        d["depth_status"] = depth_status_map.get(p.name, "healthy")
        d["redshirt_used"] = getattr(p, "redshirt_used", False)
        d["redshirt_eligible"] = (
            not getattr(p, "redshirt_used", False)
            and getattr(p, "season_games_played", 0) <= 4
            and getattr(p, "year", "") not in ("Graduate", "graduate")
        )
        serialized.append(d)

    return {
        "team_name": team_name,
        "roster": serialized,
        "players": serialized,
        "roster_size": len(team.players),
        "prestige": prestige,
        "installation": _team_installation_summary(season, team_name),
    }


@app.get("/sessions/{session_id}/teams/{team_name}/chemistry")
def get_team_chemistry(session_id: str, team_name: str):
    """Team chemistry snapshot — composition + per-player attribute block.

    Recomputes on every read (cheap) so it always reflects the latest drift
    consolidation and current per-game variable values.
    """
    from engine.chemistry import compute_chemistry, drift_indicator

    session = _get_session(session_id)
    season = _require_season(session)
    team = season.teams.get(team_name)
    if not team:
        raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")

    # Resolve HC for this team (may be None in non-dynasty modes).
    staffs = session.get("coaching_staffs") or {}
    dynasty = session.get("dynasty")
    if not staffs and dynasty and getattr(dynasty, "_coaching_staffs", None):
        staffs = dynasty._coaching_staffs
    staff = staffs.get(team_name) if staffs else None
    hc = staff.get("head_coach") if staff else None

    state = compute_chemistry(team, hc)

    def _player_chem(p):
        return {
            "name": p.name,
            "position": p.position,
            "year": p.year,
            "overall": p.overall,
            "voice": p.voice,
            "voice_range": list(p.voice_range),
            "voice_indicator": drift_indicator(p, "voice"),
            "glue": p.glue,
            "glue_range": list(p.glue_range),
            "glue_indicator": drift_indicator(p, "glue"),
            "pull": p.pull,
            "pull_range": list(p.pull_range),
            "pull_indicator": drift_indicator(p, "pull"),
            "reach": p.reach,
            "reach_range": list(p.reach_range),
            "reach_indicator": drift_indicator(p, "reach"),
            "drama_baseline": p.drama_baseline,
            "drama_baseline_range": list(p.drama_baseline_range),
            "drama_indicator": drift_indicator(p, "drama_baseline"),
            "drama_current": p.drama_current,
            "fit": p.fit,
            "fit_current": p.fit_current,
            "head_current": p.head_current,
            "franchise": p.franchise,
            "big_stage": p.big_stage,
            "baggage": p.baggage,
            "seasons_with_team": p.seasons_with_team,
            "seasons_in_career": p.seasons_in_career,
        }

    return {
        "team_name": team_name,
        "team_state": {
            "tone": round(state.tone, 1),
            "fabric": round(state.fabric, 1),
            "drag": round(state.drag, 1),
            "tilt": round(state.tilt, 1),
            "spine": round(state.spine, 1),
            "pipeline": round(state.pipeline, 1),
            "franchise_count": state.franchise_count,
        },
        "hc": {
            "name": hc.full_name if hc else None,
            "classification": hc.classification if hc else None,
            "chemistry_archetype": hc.chemistry_archetype if hc else None,
            "message": hc.message if hc else None,
            "standard": hc.standard if hc else None,
            "growth": hc.growth if hc else None,
        } if hc else None,
        "players": [_player_chem(p) for p in team.players],
    }


class UpdatePlayerRequest(BaseModel):
    player_name: str
    number: Optional[int] = None
    position: Optional[str] = None


from engine.recruiting import POSITIONS as ROSTER_POSITIONS

VALID_POSITIONS = set(ROSTER_POSITIONS)


@app.put("/sessions/{session_id}/season/roster/{team_name}")
def update_team_roster(session_id: str, team_name: str, updates: List[UpdatePlayerRequest]):
    session = _get_session(session_id)
    season = _require_season(session)
    team = season.teams.get(team_name)
    if not team:
        raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")

    used_numbers = {p.number for p in team.players}
    updated = []
    errors = []
    for upd in updates:
        player = next((p for p in team.players if p.name == upd.player_name), None)
        if not player:
            errors.append(f"Player '{upd.player_name}' not found")
            continue
        if upd.number is not None:
            if upd.number < 1 or upd.number > 99:
                errors.append(f"Invalid number {upd.number} for {upd.player_name} (must be 1-99)")
                continue
            if upd.number != player.number and upd.number in used_numbers:
                errors.append(f"Number {upd.number} already taken on roster")
                continue
            used_numbers.discard(player.number)
            player.number = upd.number
            used_numbers.add(upd.number)
        if upd.position is not None:
            if upd.position not in VALID_POSITIONS:
                errors.append(f"Invalid position '{upd.position}' for {upd.player_name}")
                continue
            player.position = upd.position
        updated.append(upd.player_name)

    result = {"updated": updated, "roster": [_serialize_player(p) for p in team.players]}
    if errors:
        result["errors"] = errors
    return result


# ─── College editor: rename teams, edit/move/add players ─────────
_EDITABLE_PLAYER_FIELDS = {
    "name", "number", "position", "speed", "stamina", "kicking", "lateral_skill",
    "tackling", "agility", "power", "awareness", "hands", "kick_power", "kick_accuracy",
    "year", "height", "weight", "hometown_city", "hometown_state", "hometown_country",
    "high_school", "nationality", "potential", "development", "redshirt", "archetype",
    "variance_archetype",
}


class EditPlayerRequest(BaseModel):
    fields: Dict[str, object]


class MovePlayerRequest(BaseModel):
    player_name: str
    from_team: str
    to_team: str


class AddPlayerRequest(BaseModel):
    team: str
    name: str
    position: str = "RB"
    attributes: Dict[str, object] = {}


class RenameTeamRequest(BaseModel):
    new_name: str


def _find_player(team, player_name):
    return next((p for p in team.players if p.name == player_name), None)


@app.patch("/sessions/{session_id}/season/player/{team_name}/{player_name}")
def edit_player(session_id: str, team_name: str, player_name: str, req: EditPlayerRequest):
    """Edit a player's name and attributes in place."""
    season = _require_season(_get_session(session_id))
    team = season.teams.get(team_name)
    if not team:
        raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")
    player = _find_player(team, player_name)
    if not player:
        raise HTTPException(status_code=404, detail=f"Player '{player_name}' not found")
    applied = []
    for k, v in req.fields.items():
        if k in _EDITABLE_PLAYER_FIELDS and hasattr(player, k):
            try:
                setattr(player, k, v)
                applied.append(k)
            except Exception:
                pass
    return {"updated": applied, "player": _serialize_player(player)}


@app.post("/sessions/{session_id}/season/player/move")
def move_player(session_id: str, req: MovePlayerRequest):
    """Move a player from one team to another."""
    season = _require_season(_get_session(session_id))
    src = season.teams.get(req.from_team)
    dst = season.teams.get(req.to_team)
    if not src or not dst:
        raise HTTPException(status_code=404, detail="Team not found")
    player = _find_player(src, req.player_name)
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")
    src.players.remove(player)
    # avoid number clash on the destination roster
    used = {p.number for p in dst.players}
    if player.number in used:
        player.number = next((n for n in range(1, 100) if n not in used), player.number)
    dst.players.append(player)
    return {"moved": True, "to_team": req.to_team}


@app.post("/sessions/{session_id}/season/player/add")
def add_player(session_id: str, req: AddPlayerRequest):
    """Create a new player on a team (assign a recruit/player anywhere)."""
    from engine.game_engine import Player, assign_archetype
    season = _require_season(_get_session(session_id))
    team = season.teams.get(req.team)
    if not team:
        raise HTTPException(status_code=404, detail=f"Team '{req.team}' not found")
    used = {p.number for p in team.players}
    attrs = req.attributes or {}
    number = int(attrs.get("number", next((n for n in range(1, 100) if n not in used), 99)))
    base = dict(speed=70, stamina=70, kicking=70, lateral_skill=70, tackling=70)
    for k in base:
        if k in attrs:
            base[k] = int(attrs[k])
    player = Player(number=number, name=req.name, position=req.position, **base)
    for k, v in attrs.items():
        if k in _EDITABLE_PLAYER_FIELDS and hasattr(player, k) and k not in base and k != "number":
            try:
                setattr(player, k, v)
            except Exception:
                pass
    try:
        assign_archetype(player)
    except Exception:
        pass
    team.players.append(player)
    return {"added": True, "player": _serialize_player(player)}


def _rename_team_everywhere(season, old: str, new: str):
    """Rename a team across every reference: roster key, schedule, conferences."""
    team = season.teams.pop(old)
    if hasattr(team, "name"):
        team.name = new
    season.teams[new] = team
    if getattr(season, "team_conferences", None) and old in season.team_conferences:
        season.team_conferences[new] = season.team_conferences.pop(old)
    if getattr(season, "conferences", None):
        for conf, members in list(season.conferences.items()):
            season.conferences[conf] = [new if m == old else m for m in members]
    sc = getattr(season, "style_configs", None)
    if sc and old in sc:
        sc[new] = sc.pop(old)
    game_lists = [getattr(season, "schedule", []) or [],
                  getattr(season, "playoff_bracket", []) or []]
    for glist in game_lists:
        for g in glist:
            if getattr(g, "home_team", None) == old:
                g.home_team = new
            if getattr(g, "away_team", None) == old:
                g.away_team = new
    for bg in getattr(season, "bowl_games", []) or []:
        g = getattr(bg, "game", None)
        if g:
            if getattr(g, "home_team", None) == old:
                g.home_team = new
            if getattr(g, "away_team", None) == old:
                g.away_team = new
    rec = getattr(team, "record", None)
    if rec is not None and hasattr(rec, "team_name"):
        rec.team_name = new


@app.patch("/sessions/{session_id}/season/team/{team_name}/rename")
def rename_team(session_id: str, team_name: str, req: RenameTeamRequest):
    """Rename a team across the whole season (best done before/early in the sim)."""
    session = _get_session(session_id)
    season = _require_season(session)
    new = req.new_name.strip()
    if team_name not in season.teams:
        raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")
    if not new:
        raise HTTPException(status_code=400, detail="New name is empty")
    if new in season.teams:
        raise HTTPException(status_code=400, detail=f"'{new}' already exists")
    _rename_team_everywhere(season, team_name, new)
    ht = session.get("human_teams") or []
    session["human_teams"] = [new if t == team_name else t for t in ht]
    return {"renamed": True, "old_name": team_name, "new_name": new}


@app.get("/sessions/{session_id}/season/player-stats")
def season_player_stats(
    session_id: str,
    conference: Optional[str] = Query(None),
    team: Optional[str] = Query(None),
    position: Optional[str] = Query(None),
    min_touches: int = Query(0),
):
    session = _get_session(session_id)
    season = _require_season(session)

    player_agg: dict = {}

    for game in season.schedule:
        if not game.completed or not getattr(game, "full_result", None):
            continue
        fr = game.full_result
        ps = fr.get("player_stats", {})
        for side, team_name in [("home", game.home_team), ("away", game.away_team)]:
            conf = season.team_conferences.get(team_name, "")
            if conference and conf != conference:
                continue
            if team and team_name != team:
                continue
            for p in ps.get(side, []):
                key = f"{team_name}|{p['name']}"
                if key not in player_agg:
                    player_agg[key] = {
                        "name": p["name"],
                        "team": team_name,
                        "conference": conf,
                        "tag": p.get("tag", ""),
                        "archetype": p.get("archetype", ""),
                        "games_played": 0,
                        "touches": 0,
                        "rush_carries": 0,
                        "yards": 0,
                        "rushing_yards": 0,
                        "rushing_tds": 0,
                        "lateral_yards": 0,
                        "tds": 0,
                        "fumbles": 0,
                        "laterals_thrown": 0,
                        "lateral_receptions": 0,
                        "lateral_assists": 0,
                        "lateral_tds": 0,
                        "kick_att": 0,
                        "kick_made": 0,
                        "pk_att": 0,
                        "pk_made": 0,
                        "dk_att": 0,
                        "dk_made": 0,
                        "kick_deflections": 0,
                        "kick_passes_thrown": 0,
                        "kick_passes_completed": 0,
                        "kick_pass_yards": 0,
                        "kick_pass_tds": 0,
                        "kick_pass_receiving_yards": 0,
                        "kick_pass_receiving_tds": 0,
                        "kick_pass_interceptions_thrown": 0,
                        "kick_pass_receptions": 0,
                        "kick_pass_ints": 0,
                        "keeper_bells": 0,
                        "coverage_snaps": 0,
                        "keeper_tackles": 0,
                        "kick_returns": 0,
                        "kick_return_yards": 0,
                        "kick_return_tds": 0,
                        "punt_returns": 0,
                        "punt_return_yards": 0,
                        "punt_return_tds": 0,
                        "muffs": 0,
                        "st_tackles": 0,
                        "tackles": 0,
                        "tfl": 0,
                        "sacks": 0,
                        "hurries": 0,
                    }
                agg = player_agg[key]
                from engine.kick_pass_stats import with_split
                p = with_split(p)
                agg["games_played"] += 1
                if not agg["tag"]:
                    agg["tag"] = p.get("tag", "")
                if not agg["archetype"] or agg["archetype"] == "—":
                    agg["archetype"] = p.get("archetype", "")
                for stat in [
                    "touches", "rush_carries", "yards", "rushing_yards",
                    "rushing_tds", "lateral_yards",
                    "tds", "fumbles", "laterals_thrown", "lateral_receptions",
                    "lateral_assists", "lateral_tds", "kick_att", "kick_made",
                    "pk_att", "pk_made", "dk_att", "dk_made",
                    "kick_deflections",
                    "kick_passes_thrown", "kick_passes_completed",
                    "kick_pass_yards", "kick_pass_tds",
                    "kick_pass_receiving_yards", "kick_pass_receiving_tds",
                    "kick_pass_interceptions_thrown",
                    "kick_pass_receptions", "kick_pass_ints",
                    "keeper_bells", "coverage_snaps",
                    "keeper_tackles", "kick_returns", "kick_return_yards",
                    "kick_return_tds", "punt_returns", "punt_return_yards",
                    "punt_return_tds", "muffs", "st_tackles",
                    "tackles", "tfl", "sacks", "hurries",
                ]:
                    agg[stat] += p.get(stat, 0)

    results = list(player_agg.values())
    if position:
        pos_upper = position.upper()
        results = [r for r in results if pos_upper in r["tag"].upper()]
    if min_touches > 0:
        results = [r for r in results if r["touches"] >= min_touches or r.get("tackles", 0) > 0 or r.get("sacks", 0) > 0 or r.get("st_tackles", 0) > 0]

    for r in results:
        r["yards_per_touch"] = round(r["yards"] / max(1, r["touches"]), 1)
        r["yards_per_carry"] = round(r["rushing_yards"] / max(1, r["rush_carries"]), 1)
        r["kick_pct"] = round(r["kick_made"] / max(1, r["kick_att"]) * 100, 1)
        r["pk_pct"] = round(r["pk_made"] / max(1, r["pk_att"]) * 100, 1)
        r["dk_pct"] = round(r["dk_made"] / max(1, r["dk_att"]) * 100, 1)
        r["total_return_yards"] = r["kick_return_yards"] + r["punt_return_yards"]
        r["total_return_tds"] = r["kick_return_tds"] + r["punt_return_tds"]

    results.sort(key=lambda x: x["yards"], reverse=True)

    return {"players": results, "count": len(results)}


@app.get("/sessions/{session_id}/season/schedule")
def season_schedule(
    session_id: str,
    week: Optional[int] = Query(None),
    team: Optional[str] = Query(None),
    completed_only: bool = Query(False),
    include_full_result: bool = Query(False),
):
    session = _get_session(session_id)
    season = _require_season(session)

    games = season.schedule
    if week is not None:
        games = [g for g in games if g.week == week]
    if team is not None:
        games = [g for g in games if g.home_team == team or g.away_team == team]
    if completed_only:
        games = [g for g in games if g.completed]

    return {"games": [_serialize_game(g, include_full_result=include_full_result) for g in games], "count": len(games)}


@app.get("/sessions/{session_id}/season/polls")
def season_polls(session_id: str, week: Optional[int] = Query(None)):
    session = _get_session(session_id)
    season = _require_season(session)

    dynasty = session.get("dynasty")
    prestige_map = None
    if dynasty and hasattr(dynasty, "team_prestige") and dynasty.team_prestige:
        prestige_map = dynasty.team_prestige

    polls = season.weekly_polls
    if week is not None:
        polls = [p for p in polls if p.week == week]

    return {"polls": [_serialize_poll(p, prestige_map=prestige_map) for p in polls]}


@app.get("/sessions/{session_id}/season/conferences")
def season_conferences(session_id: str):
    session = _get_session(session_id)
    season = _require_season(session)

    conf_data = {}
    for conf_name, conf_teams in season.conferences.items():
        conf_standings = season.get_conference_standings(conf_name)
        conf_data[conf_name] = {
            "teams": conf_teams,
            "standings": [_serialize_team_record(r) for r in conf_standings],
        }

    champions = season.get_conference_champions()

    return {"conferences": conf_data, "champions": champions}


@app.get("/sessions/{session_id}/season/power-rankings")
def power_rankings(session_id: str):
    session = _get_session(session_id)
    season = _require_season(session)

    rankings = season.get_all_power_rankings()
    result = []
    for rank, (team_name, power_index, quality_wins) in enumerate(rankings, 1):
        result.append({
            "rank": rank,
            "team_name": team_name,
            "power_index": round(power_index, 2),
            "quality_wins": quality_wins,
        })

    return {"rankings": result}


@app.get("/sessions/{session_id}/season/playoff-bracket")
def playoff_bracket(session_id: str):
    session = _get_session(session_id)
    season = _require_season(session)

    field = season.postseason_field()
    if not season.playoff_bracket and not field:
        return {"bracket": [], "field": [], "rounds": [], "champion": None,
                "message": "The playoff field has not been announced yet"}

    # Actual scheduled and played games retain the existing API contract.
    # Later bracket slots are separate from game records.
    seeds = [t["team_name"] for t in field]
    return {
        "bracket": [_serialize_game(g, include_full_result=True) for g in season.playoff_bracket],
        "field": field,
        "rounds": season._build_bracket_matchups(seeds, len(seeds)) if seeds else [],
        "champion": season.champion,
    }


@app.get("/sessions/{session_id}/season/bowl-results")
def bowl_results(session_id: str):
    session = _get_session(session_id)
    season = _require_season(session)

    if not season.bowl_games:
        return {"bowl_results": [], "message": "No bowl games have been announced"}

    results = []
    for bg in season.bowl_games:
        results.append({
            "name": bg.name,
            "tier": bg.tier,
            "game": _serialize_game(bg.game, include_full_result=True),
            "team_1_seed": bg.team_1_seed,
            "team_2_seed": bg.team_2_seed,
            "team_1_record": bg.team_1_record,
            "team_2_record": bg.team_2_record,
        })

    return {"bowl_results": results}


def _apply_awards_to_players(season, honors) -> None:
    """Write computed awards onto Player objects so roster endpoints include them."""
    # Build player lookup: (team_name, player_name) -> Player
    player_lookup = {}
    for team_name, team in season.teams.items():
        for p in team.players:
            player_lookup[(team_name, p.name)] = p

    for winner, level in honors.all_winners():
        key = (winner.team_name, winner.player_name)
        player = player_lookup.get(key)
        if player is not None:
            if not hasattr(player, "career_awards"):
                player.career_awards = []
            # Avoid duplicates on repeated endpoint calls
            entry = {"year": honors.year, "award": winner.award_name, "level": level,
                     "team": winner.team_name, "position": winner.position}
            if entry not in player.career_awards:
                player.career_awards.append(entry)


def _finalized_college_honors(session: dict):
    """One final package for APIs, pages, archives and dynasty history."""
    from engine.awards import finalize_season_awards

    season = _require_season(session)
    if session.get("phase") != "complete":
        return None
    existing = getattr(season, "_final_season_honors", None)
    if existing is not None:
        return existing
    dynasty = session.get("dynasty")
    year = dynasty.current_year if dynasty else None
    previous = dynasty.seasons.get(year - 1) if dynasty and year else None
    prev_wins = {name: r.wins for name, r in previous.standings.items()} if previous else None
    honors = finalize_season_awards(season, year=year, prev_season_wins=prev_wins)
    if honors is not None:
        _apply_awards_to_players(season, honors)
    return honors


@app.get("/sessions/{session_id}/season/awards")
def season_awards(session_id: str):
    session = _get_session(session_id)
    season = _require_season(session)
    honors = _finalized_college_honors(session)
    if honors is None:
        return {"status": "pending", "individual_awards": [],
                "media_awards": [], "coach_of_year": None,
                "most_improved": None, "weekly_awards": season.weekly_awards}
    return {**honors.to_dict(), "status": "final",
            "weekly_awards": season.weekly_awards}


# ═══════════════════════════════════════════════════════════════
# SEASON ARCHIVES — persist completed season data to SQLite
# ═══════════════════════════════════════════════════════════════

def _build_college_archive(session: dict, session_id: str, include_full_result: bool = True) -> dict:
    """Build a self-contained archive snapshot of a college season."""
    season = _require_season(session)

    standings = _serialize_standings(season)
    schedule = [_serialize_game(g, include_full_result=include_full_result) for g in season.schedule]

    polls = []
    prestige_map = {}
    dynasty = session.get("dynasty")
    if dynasty and hasattr(dynasty, "team_prestige"):
        prestige_map = dynasty.team_prestige or {}
    for p in season.weekly_polls:
        polls.append(_serialize_poll(p, prestige_map=prestige_map))

    # Conferences
    conferences = {}
    if season.conferences:
        for conf_name, conf_teams in season.conferences.items():
            conferences[conf_name] = list(conf_teams)

    # Bowl games
    bowl_games = []
    for bg in season.bowl_games:
        bowl_games.append({
            "name": bg.name,
            "tier": bg.tier,
            "game": _serialize_game(bg.game, include_full_result=True),
            "team_1_seed": bg.team_1_seed,
            "team_2_seed": bg.team_2_seed,
            "team_1_record": bg.team_1_record,
            "team_2_record": bg.team_2_record,
        })

    # Playoff bracket
    playoff = [_serialize_game(g, include_full_result=True) for g in season.playoff_bracket]

    # Autosaves are snapshots, not award elections. Only copy final honors.
    season_honors = getattr(season, "_final_season_honors", None)
    awards = (season_honors.to_dict()
              if season_honors is not None and session.get("phase") == "complete" else None)

    # Team rosters (player snapshots)
    team_rosters = {}
    for team_name, team in season.teams.items():
        team_rosters[team_name] = {
            "players": [_serialize_player(p) for p in team.players],
            "mascot": getattr(team, "mascot", ""),
            "abbreviation": getattr(team, "abbreviation", ""),
        }

    label = season.name
    if dynasty:
        label = f"{dynasty.dynasty_name} ({dynasty.current_year})"

    return {
        "type": "college",
        "label": label,
        "session_id": session_id,
        "season_name": season.name,
        "champion": season.champion,
        "team_count": len(season.teams),
        "total_games": len(season.schedule),
        "games_played": sum(1 for g in season.schedule if g.completed),
        "standings": standings,
        "schedule": schedule,
        "polls": polls,
        "conferences": conferences,
        "bowl_games": bowl_games,
        "playoff_bracket": playoff,
        "awards": awards,
        "weekly_awards": list(getattr(season, "weekly_awards", [])),
        "team_rosters": team_rosters,
        "is_dynasty": dynasty is not None,
        "dynasty_name": dynasty.dynasty_name if dynasty else None,
        "dynasty_year": dynasty.current_year if dynasty else None,
        "team_conferences": dict(season.team_conferences) if season.team_conferences else {},
        "style_configs": dict(season.style_configs) if season.style_configs else {},
        "playbook_assignments": season.playbook_assignments,
    }


def _build_fiv_archive() -> dict:
    """Build a self-contained archive snapshot of the current FIV cycle."""
    from engine.fiv import load_fiv_rankings
    fiv_data = _get_fiv_cycle_data()
    if not fiv_data:
        raise HTTPException(status_code=404, detail="No active FIV cycle to archive")

    rankings = load_fiv_rankings()
    rankings_data = rankings.to_dict() if rankings else None

    cycle_num = fiv_data.get("cycle_number", 0)
    phase = fiv_data.get("phase", "unknown")
    host = fiv_data.get("host_nation", "")

    return {
        "type": "fiv",
        "label": f"FIV Cycle {cycle_num}",
        "cycle_number": cycle_num,
        "phase": phase,
        "host_nation": host,
        "fiv_data": fiv_data,
        "rankings": rankings_data,
    }


@app.post("/archives/college/{session_id}")
def archive_college_season(session_id: str):
    """Archive a college season to persistent storage."""
    from engine.db import save_season_archive
    session = _get_session(session_id)
    snapshot = _build_college_archive(session, session_id)
    archive_key = f"college_{session_id}_{int(time.time())}"
    save_season_archive(archive_key, snapshot)
    return {"archive_key": archive_key, "label": snapshot["label"], "message": "Season archived successfully"}


def _autosave_college(session_id: str):
    """Persist a college season that has no live save as a stats snapshot.

    A season you can play has a live save, written after every sim, and the
    Saves page hides this snapshot whenever that save exists. Writing a full
    copy of the league every week as well made each sim slower and the
    database bigger as the season went on, so a playable season skips it and
    drops any copy left from before.
    """
    from engine.db import save_season_archive, delete_season_archive
    from engine import live_saves
    session = sessions.get(session_id)
    if not session or session.get("season") is None:
        return
    if live_saves.has_game(session):
        try:
            delete_season_archive(f"college_{session_id}")
        except Exception:
            logger.debug("old autosave not removed", exc_info=True)
        return
    try:
        snapshot = _build_college_archive(session, session_id, include_full_result=False)
        snapshot["auto"] = True
        save_season_archive(f"college_{session_id}", snapshot)
    except Exception:
        logger.debug("college autosave skipped", exc_info=True)


@app.post("/archives/fiv")
def archive_fiv_cycle():
    """Archive the current FIV cycle to persistent storage."""
    from engine.db import save_season_archive
    snapshot = _build_fiv_archive()
    archive_key = f"fiv_cycle_{snapshot['cycle_number']}_{int(time.time())}"
    save_season_archive(archive_key, snapshot)
    return {"archive_key": archive_key, "label": snapshot["label"], "message": "FIV cycle archived successfully"}


@app.get("/archives")
def list_archives():
    """List all archived seasons."""
    from engine.db import list_season_archives
    archives = list_season_archives()
    return {"archives": archives}


@app.get("/archives/{archive_key}")
def get_archive(archive_key: str):
    """Load a specific archived season."""
    from engine.db import load_season_archive
    data = load_season_archive(archive_key)
    if data is None:
        raise HTTPException(status_code=404, detail="Archive not found")
    return data


@app.delete("/archives/{archive_key}")
def remove_archive(archive_key: str):
    """Delete an archived season."""
    from engine.db import delete_season_archive
    delete_season_archive(archive_key)
    return {"message": "Archive deleted"}


# ═══════════════════════════════════════════════════════════════
# SAVE HISTORY — browse / restore previous versions of any save
# ═══════════════════════════════════════════════════════════════

@app.get("/history")
def list_history(save_type: Optional[str] = None, limit: int = 100):
    """List all historical save versions, optionally filtered by save_type."""
    from engine.db import list_all_save_history
    entries = list_all_save_history(save_type=save_type, limit=limit)
    return {"history": entries}


@app.get("/history/{save_type}/{save_key}")
def get_save_history(save_type: str, save_key: str, limit: int = 50):
    """List previous versions of a specific save."""
    from engine.db import list_save_history
    entries = list_save_history(save_type, save_key, limit=limit)
    return {"history": entries, "save_type": save_type, "save_key": save_key}


@app.get("/history/entry/{history_id}")
def get_history_entry(history_id: int):
    """Load the full data of a historical save version."""
    from engine.db import load_save_history_entry
    data = load_save_history_entry(history_id)
    if data is None:
        raise HTTPException(status_code=404, detail="History entry not found")
    return data


@app.post("/history/restore/{history_id}")
def restore_history_entry(history_id: int):
    """Restore a historical save version as the current save.

    The current save is snapshotted to history first, so nothing is lost.
    """
    from engine.db import restore_save_from_history
    ok = restore_save_from_history(history_id)
    if not ok:
        raise HTTPException(status_code=404, detail="History entry not found")
    return {"message": "Save restored from history", "restored_history_id": history_id}


@app.post("/history/prune")
def prune_history(keep_per_key: int = 20):
    """Delete old history entries, keeping the newest `keep_per_key` per save."""
    from engine.db import prune_save_history
    prune_save_history(keep_per_key=keep_per_key)
    return {"message": f"Pruned history, kept newest {keep_per_key} per save"}


@app.post("/sessions/{session_id}/dynasty")
def create_dynasty_endpoint(session_id: str, req: CreateDynastyRequest):
    from engine.geography import get_geographic_conference_defaults
    from engine.db import save_dynasty as db_save_dynasty
    session = _get_session(session_id)

    teams = load_teams_from_directory(TEAMS_DIR, fresh=True)
    team_names = list(teams.keys())

    if req.coach_team not in teams:
        raise HTTPException(status_code=400, detail=f"Team '{req.coach_team}' not found")

    from engine.custom_playbooks import library_snapshot, resolve_choices
    try:
        books = resolve_choices(req.playbooks)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    dynasty = create_dynasty(
        dynasty_name=req.dynasty_name,
        coach_name=req.coach_name,
        coach_team=req.coach_team,
        starting_year=req.starting_year,
        games_per_team=req.games_per_team,
        playoff_size=req.playoff_size,
        bowl_count=req.bowl_count,
    )
    dynasty.bonus_possessions = bool(req.bonus_possessions)
    dynasty.seventh_down_flags = bool(req.seventh_down_flags)
    dynasty.elects = bool(req.elects)
    # The mix saved in the editor before setup, if any (engine/nationality_mix.py).
    try:
        from engine.nationality_mix import load_pregame
        dynasty.nationality_mix = load_pregame()
    except Exception:
        dynasty.nationality_mix = None

    if books:
        dynasty.playbook_assignments[req.coach_team] = books
    if req.computer_playbooks:
        dynasty.pending_computer_books = library_snapshot()

    if req.conferences:
        conferences = req.conferences
    else:
        conferences = get_geographic_conference_defaults(TEAMS_DIR, team_names, req.num_conferences)
    for conf_name, conf_teams in conferences.items():
        dynasty.add_conference(conf_name, conf_teams)

    if req.history_years > 0:
        dynasty.simulate_history(
            num_years=req.history_years,
            teams_dir=TEAMS_DIR,
            games_per_team=req.games_per_team,
            playoff_size=req.playoff_size,
        )

    session["dynasty"] = dynasty
    session["phase"] = "setup"
    session["injury_tracker"] = None
    session["season"] = None
    session["program_archetype"] = req.program_archetype

    # Persist dynasty to database
    db_save_dynasty(dynasty, save_key=session_id)

    # Build the HS league and recruiting board after the response goes out
    # (about 7 seconds on a dev machine), then save again. Pages and steps
    # that need it wait for this build instead of starting another.
    try:
        from engine.college_feeder import build_college_feeder_in_background
        build_college_feeder_in_background(
            dynasty, req.starting_year, list(teams.keys()),
            on_done=lambda d: db_save_dynasty(d, save_key=session_id))
    except Exception:
        pass  # Non-critical — will be created on first use or first offseason

    return _serialize_dynasty_status(session)


@app.get("/sessions/{session_id}/dynasty/non-conference-opponents")
def dynasty_non_conference_opponents(
    session_id: str,
    team: Optional[str] = Query(None, description="Team name (defaults to coach team)"),
    games_per_team: int = Query(12),
):
    """Get available non-conference opponents for a dynasty team, using dynasty prestige."""
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)

    team_name = team or dynasty.coach.team_name
    all_teams = load_teams_from_directory(TEAMS_DIR)
    if team_name not in all_teams:
        raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")

    conf_dict = dynasty.get_conferences_dict()
    team_conf_map = {}
    for conf_name, conf_teams in conf_dict.items():
        for t in conf_teams:
            team_conf_map[t] = conf_name

    # Use dynasty prestige if available, otherwise estimate from roster
    prestige_map = dynasty.team_prestige if dynasty.team_prestige else None

    opponents = get_available_non_conference_opponents(
        team_name=team_name,
        all_teams=all_teams,
        conferences=conf_dict,
        team_conferences=team_conf_map,
        team_prestige=prestige_map,
    )

    my_conf = team_conf_map.get(team_name, "")
    my_conf_size = 0
    for conf_name, conf_teams in conf_dict.items():
        if team_name in conf_teams:
            my_conf_size = len(conf_teams)
            break

    nc_slots = get_non_conference_slots(games_per_team, my_conf_size)
    my_prestige = dynasty.get_team_prestige(team_name)

    return {
        "team": team_name,
        "conference": my_conf,
        "conference_size": my_conf_size,
        "non_conference_slots": nc_slots,
        "team_prestige": my_prestige,
        "opponents": opponents,
        "total_opponents": len(opponents),
    }


@app.post("/sessions/{session_id}/dynasty/start-season")
def dynasty_start_season(session_id: str, req: DynastyStartSeasonRequest):
    from engine.injuries import InjuryTracker
    from engine.draftyqueenz import DraftyQueenzManager
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)

    if session["phase"] not in ("setup", "finalize"):
        raise HTTPException(status_code=400, detail=f"Cannot start season in phase '{session['phase']}'")

    # Use dynasty-level season settings (set at creation)
    games_per_team = dynasty.games_per_team
    playoff_size = dynasty.playoff_size
    bowl_count = dynasty.bowl_count

    # Build archetype map: human team gets the user's chosen archetype,
    # falling back to the archetype stored when the dynasty was created
    arch = req.program_archetype or session.get("program_archetype")
    dyn_archetypes = None
    if arch:
        dyn_archetypes = {dynasty.coach.team_name: arch}

    teams, team_states = load_teams_with_states(
        TEAMS_DIR, fresh=True,
        team_archetypes=dyn_archetypes,
    )

    # Delay restoration until custom programs have also been constructed.
    # Do not consume the saved roster until season setup succeeds.
    next_rosters = getattr(dynasty, "_next_season_rosters", None)

    seed = req.ai_seed if req.ai_seed is not None else random.randint(0, 999999)
    ai_configs = auto_assign_all_teams(
        TEAMS_DIR,
        human_teams=[dynasty.coach.team_name],
        human_configs={
            dynasty.coach.team_name: {
                "offense_style": req.offense_style,
                "defense_style": req.defense_style,
                "st_scheme": req.st_scheme,
                **{f"delta_{unit}": sid for unit, sid in (req.delta_schemes or {}).items() if sid},
            }
        },
        seed=seed,
        coaching_staffs=dynasty._coaching_staffs or {},
    )

    from engine.coach_school_continuity import planned_schools
    next_schools = planned_schools(dynasty, dynasty.current_year)
    style_configs = {}
    for tname in teams:
        style_configs[tname] = dict(ai_configs.get(
            tname, {"offense_style": "balanced", "defense_style": "swarm", "st_scheme": "aces"}
        ))
        if tname != dynasty.coach.team_name:
            style_configs[tname].update(next_schools.get(tname, {}))

    from engine.custom_playbooks import apply_schools, resolve_choices
    if req.playbooks is not None:
        try:
            books = resolve_choices(req.playbooks)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if books:
            dynasty.playbook_assignments[dynasty.coach.team_name] = books
        else:
            dynasty.playbook_assignments.pop(dynasty.coach.team_name, None)
    apply_schools(style_configs, dynasty.playbook_assignments)

    pinned = None
    if req.pinned_matchups:
        pinned = [(pair[0], pair[1]) for pair in req.pinned_matchups if len(pair) == 2]

    apply_pending_alignment(dynasty)
    conf_dict = dynasty.get_conferences_dict()

    # ── Program registry: add custom programs, drop retired ones ──
    # Applied here (the season boundary) so the schedule rebuilds around the new
    # team set and constraints (even counts, etc.) are enforced by create_season.
    from engine.custom_programs import build_team as _build_custom
    for spec in getattr(dynasty, "custom_programs", []) or []:
        tname = spec.get("team_name")
        if not tname or tname in teams:
            continue
        try:
            t = _build_custom(spec)
            teams[tname] = t
            team_states[tname] = t.state
            dynasty.team_prestige[tname] = int(spec.get("prestige", 50))
            style_configs[tname] = ai_configs.get(
                tname, {"offense_style": "balanced", "defense_style": "swarm", "st_scheme": "aces"}
            )
        except Exception:
            logger.warning("custom program %s failed to generate", tname, exc_info=True)
    # Odd number of active programs: retire Coast Guard (Merchant Marine if
    # Coast Guard is the human's program or already gone) so the schedule
    # pairs cleanly. Retiring a different program beforehand still works.
    _retired_now = set(getattr(dynasty, "retired_programs", []) or [])
    _active_now = {t for members in conf_dict.values() for t in members
                   if t in teams and t not in _retired_now}
    auto_retired = None
    if len(_active_now) % 2 != 0:
        _human = getattr(dynasty.coach, "team_name", "")
        for _cand in ("Coast Guard", "Merchant Marine"):
            if _cand in _active_now and _cand != _human:
                if not getattr(dynasty, "retired_programs", None):
                    dynasty.retired_programs = []
                dynasty.retired_programs.append(_cand)
                dynasty._pending_retired_dispersal.append(_cand)
                for _conf in dynasty.conferences.values():
                    if _cand in _conf.teams:
                        _conf.teams.remove(_cand)
                auto_retired = _cand
                logger.info("odd program count: auto retired %s", _cand)
                break

    from engine.roster_continuity import assign_opening_roster_ids
    assign_opening_roster_ids(teams, next_rosters or {}, dynasty.current_year)
    if next_rosters:
        from engine.roster_continuity import restore_finalized_rosters
        try:
            restore_finalized_rosters(teams, next_rosters)
        except ValueError as exc:
            logger.error("Cannot restore finalized dynasty roster: %s", exc)
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    retired = set(getattr(dynasty, "retired_programs", []) or [])
    from engine.roster_continuity import retired_dispersal_sources
    dispersal_sources = retired_dispersal_sources(
        retired, dynasty._pending_retired_dispersal, next_rosters)
    if retired:
        # Don't delete a newly retired program's non-graduating players — randomly
        # reassign them to active teams (free-agent dispersal). Coaches stay
        # attached to the frozen program (preserved, not deleted).
        leftovers = []
        for rt in dispersal_sources:
            rteam = teams.get(rt)
            if rteam:
                for p in rteam.players:
                    if str(getattr(p, "year", "")).lower() != "graduate":
                        leftovers.append(p)
        conf_dict = {c: [t for t in members if t not in retired] for c, members in conf_dict.items()}
        for rt in retired:
            teams.pop(rt, None)
        active = [n for n in teams if any(n in m for m in conf_dict.values())]
        disp_rng = random.Random(dynasty.current_year + 7)
        for p in leftovers:
            if not active:
                break
            tgt = teams[disp_rng.choice(active)]
            used = {pp.number for pp in tgt.players}
            if p.number in used:
                p.number = next((n for n in range(1, 100) if n not in used), p.number)
            tgt.players.append(p)
    # Schedule only teams that are actually in a conference.
    conf_team_set = {t for members in conf_dict.values() for t in members}
    teams = {n: t for n, t in teams.items() if n in conf_team_set}

    # Enforce an even number of active programs so the schedule pairs cleanly.
    if len(teams) % 2 != 0:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Active program count is odd ({len(teams)}). Add or retire a program "
                "so the total is even before starting the season (Dynasty → Programs)."
            ),
        )

    rivalries_dict = auto_assign_rivalries(
        conferences=conf_dict,
        team_states=team_states,
        human_team=dynasty.coach.team_name,
        existing_rivalries=req.rivalries,
    )
    dynasty.rivalries = rivalries_dict

    # Ensure every active team has a coaching staff (first season → all; later
    # seasons → just newly-added programs that don't have one yet).
    from engine.coaching import generate_coaching_staff
    all_team_names = list(teams.keys())
    staff_rng = random.Random(dynasty.current_year + 42)
    for team_name in teams:
        if team_name not in dynasty._coaching_staffs:
            prestige = dynasty.team_prestige.get(team_name, 50)
            dynasty._coaching_staffs[team_name] = generate_coaching_staff(
                team_name=team_name, prestige=prestige, year=dynasty.current_year, rng=staff_rng,
                all_team_names=all_team_names,
            )
    from engine.position_staff import ensure_position_staff
    ensure_position_staff(dynasty._coaching_staffs,dynasty.team_prestige,dynasty.current_year,teams)

    computer_books = {}
    pending_books = dynasty.pending_computer_books
    if not pending_books and req.computer_playbooks:
        from engine.custom_playbooks import library_snapshot
        pending_books = library_snapshot()
    if pending_books:
        from engine.custom_playbooks import assign_computer_books

        # Programs that already run a book keep it.
        excluded = ({dynasty.coach.team_name} | set(getattr(dynasty, "retired_programs", None) or [])
                    | {t for t, books in dynasty.playbook_assignments.items() if books})
        computer_books = assign_computer_books(
            pending_books, teams, style_configs, excluded, seed,
        )

    season = create_season(
        f"{dynasty.current_year} CVL Season",
        teams,
        style_configs,
        conferences=conf_dict,
        games_per_team=games_per_team,
        team_states=team_states,
        pinned_matchups=pinned,
        rivalries=rivalries_dict,
        coaching_staffs=dynasty._coaching_staffs if dynasty._coaching_staffs else None,
        dynasty_year=dynasty.current_year,
    )

    dynasty.playbook_assignments.update(computer_books)
    dynasty.pending_computer_books = []
    session["season"] = season
    season.human_teams = list(session.get("human_teams", []))
    season.keep_play_by_play = req.keep_play_by_play
    season.bonus_possessions = bool(getattr(dynasty, "bonus_possessions", False))
    season.seventh_down_flags = bool(getattr(dynasty, "seventh_down_flags", False))
    season.elects = bool(getattr(dynasty, "elects", False))
    # Attach live prestige tracking so it updates after every game
    dynasty.attach_prestige_to_season(season)
    dynasty.attach_installations_to_season(season)
    session["phase"] = "regular"
    session["config"] = {
        "playoff_size": playoff_size,
        "bowl_count": bowl_count,
        "games_per_team": games_per_team,
    }
    session["injury_tracker"] = InjuryTracker()
    session["injury_tracker"].seed(stable_hash(f"{dynasty.dynasty_name}_{dynasty.current_year}_inj") % 999999)
    season.injury_tracker = session["injury_tracker"]
    # Front office: every program's GM sets this season's pay sheet, and the
    # strength and conditioning coach sets the injury rate and recovery.
    from engine import nil_economy
    from engine.front_office import sc_recovery_mult
    # A strength and conditioning seat the head coach left open is filled
    # from the market now, so no program plays a season without one.
    nil_economy.fill_open_sc(dynasty, dynasty.current_year)
    nil_economy.ensure(dynasty, nil_economy.rosters_from_season(season), dynasty.current_year, season)
    # Coaching pools (engine/coach_money.py): set the first season, with the
    # opening staffs priced from them, and this year's pool for any new program.
    from engine import coach_money
    coach_money.season_open(dynasty, dynasty.current_year, season)
    session["injury_tracker"].team_injury_mult =nil_economy.injury_mults(dynasty, season.teams, dynasty.current_year)
    session["injury_tracker"].team_recovery_mult = {
        t: sc_recovery_mult(nil_economy.sc_for(dynasty, t)) for t in season.teams}
    # The S&C coach is the line coach on game day too.
    season.sc_coaches = {t: nil_economy.sc_for(dynasty, t) for t in season.teams
                         if nil_economy.sc_for(dynasty, t)}

    existing_dq = session.get("dq_manager")
    if existing_dq:
        existing_dq.season_year = dynasty.current_year
        existing_dq.weekly_contests = {}
        existing_dq.donations = []
    else:
        session["dq_manager"] = DraftyQueenzManager(
            manager_name=dynasty.coach.team_name,
            season_year=dynasty.current_year,
        )

    _status = _serialize_season_status(session)
    if auto_retired:
        _status["auto_retired"] = auto_retired
    if next_rosters:
        dynasty._next_season_rosters = None
    dynasty._pending_retired_dispersal = [
        t for t in dynasty._pending_retired_dispersal if t not in dispersal_sources]
    if pending_books:
        from engine.db import save_dynasty as db_save_dynasty

        db_save_dynasty(dynasty, save_key=session_id)
    return _status


# ─── Program registry (dynasty): add / retire / restore programs ──
class AddProgramRequest(BaseModel):
    team_name: str
    conference: str
    abbreviation: str = ""
    mascot: str = "Team"
    city: str = ""
    state: str = ""
    # Left out, prestige comes from the starting level (program_archetype).
    prestige: Optional[int] = None
    program_archetype: Optional[str] = None
    color1: str = ""
    color2: str = ""


class ProgramRequest(BaseModel):
    team: str
    conference: Optional[str] = None


@app.get("/sessions/{session_id}/dynasty/programs")
def list_programs(session_id: str):
    """All programs in the dynasty: active (with conference) and retired (frozen)."""
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    custom = {s.get("team_name") for s in getattr(dynasty, "custom_programs", []) or []}
    team_conf = {}
    for conf_name, conf in dynasty.conferences.items():
        for t in conf.teams:
            team_conf[t] = conf_name
    out = []
    seen = set()
    for name, conf in team_conf.items():
        seen.add(name)
        h = dynasty.team_histories.get(name)
        out.append({
            "name": name, "conference": conf, "retired": name in retired,
            "custom": name in custom,
            "prestige": dynasty.team_prestige.get(name, 50),
            "wins": getattr(h, "total_wins", 0) if h else 0,
            "losses": getattr(h, "total_losses", 0) if h else 0,
            "championships": getattr(h, "total_championships", 0) if h else 0,
        })
    for name in retired:
        if name in seen:
            continue
        h = dynasty.team_histories.get(name)
        out.append({
            "name": name, "conference": None, "retired": True,
            "custom": name in custom, "prestige": dynasty.team_prestige.get(name, 50),
            "wins": getattr(h, "total_wins", 0) if h else 0,
            "losses": getattr(h, "total_losses", 0) if h else 0,
            "championships": getattr(h, "total_championships", 0) if h else 0,
        })
    out.sort(key=lambda p: p["name"])
    active_count = sum(1 for p in out if not p["retired"])
    pending = getattr(dynasty, "pending_alignment", None)
    return {
        "programs": out,
        "conferences": list(dynasty.conferences.keys()),
        "active_count": active_count,
        "even": active_count % 2 == 0,
        # The map the realignment screen edits: a saved one waiting for next
        # season if there is one, otherwise the current conferences.
        "alignment": pending or {c: list(conf.teams) for c, conf in dynasty.conferences.items() if conf.teams},
        "alignment_pending": bool(pending),
    }


class NationalityMixRequest(BaseModel):
    mix: Optional[Dict[str, float]] = None
    reset: bool = False


def _mix_view(mix, domestic_count):
    from engine import nationality_mix as nm
    current = nm.clean(mix) if mix else nm.clean(nm.default_mix())
    counts = nm.per_class(current, domestic_count)
    rows = []
    for n in nm.nations():
        rows.append({**n, "percent": round(current.get(n["key"], 0.0), 2),
                     "default": round(nm.clean(nm.default_mix()).get(n["key"], 0.0), 2),
                     "per_class": counts.get(n["key"], 0)})
    return {"nations": rows, "custom": not nm.is_default(mix),
            "overseas_share": round(nm.overseas_share(current) * 100, 1),
            "domestic_per_class": int(domestic_count),
            "overseas_per_class": sum(v for k, v in counts.items() if k != nm.DOMESTIC),
            "min_domestic": nm.MIN_DOMESTIC}


def _domestic_per_class(team_count):
    # Same class size as engine/college_feeder.py.
    return max(300, int(team_count) * 12)


@app.get("/editor/nationality-mix")
def get_pregame_nationality_mix():
    """The mix the next new dynasty starts with."""
    from engine.nationality_mix import load_pregame
    return _mix_view(load_pregame(), _domestic_per_class(len(load_teams_from_directory(TEAMS_DIR))))


@app.post("/editor/nationality-mix")
def set_pregame_nationality_mix(req: NationalityMixRequest):
    from engine import nationality_mix as nm
    try:
        mix = None if req.reset else nm.clean(req.mix)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    nm.save_pregame(None if nm.is_default(mix) else mix)
    return get_pregame_nationality_mix()


@app.get("/sessions/{session_id}/dynasty/nationality-mix")
def get_dynasty_nationality_mix(session_id: str):
    dynasty = _require_dynasty(_get_session(session_id))
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    teams = [t for t in dynasty.team_histories if t not in retired]
    view = _mix_view(getattr(dynasty, "nationality_mix", None), _domestic_per_class(len(teams)))
    view["takes_effect_year"] = int(dynasty.current_year) + 1
    return view


@app.post("/sessions/{session_id}/dynasty/nationality-mix")
def set_dynasty_nationality_mix(session_id: str, req: NationalityMixRequest):
    """Change where future classes come from. Classes already in the
    pipeline keep their players; the next class to enter ninth grade
    follows the new mix."""
    from engine import nationality_mix as nm
    from engine.db import save_dynasty as db_save_dynasty
    dynasty = _require_dynasty(_get_session(session_id))
    try:
        mix = None if req.reset else nm.clean(req.mix)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    dynasty.nationality_mix = None if nm.is_default(mix) else mix
    db_save_dynasty(dynasty, save_key=session_id)
    return get_dynasty_nationality_mix(session_id)


class DynastyAlignmentRequest(BaseModel):
    conferences: Dict[str, List[str]]


CONFERENCE_MIN, CONFERENCE_MAX = 8, 20


def conference_size_problem(conferences: Dict[str, List[str]]) -> Optional[str]:
    """Plain message for the first conference outside 8 to 20 programs, or None."""
    for name, teams in sorted(conferences.items()):
        if teams and not CONFERENCE_MIN <= len(teams) <= CONFERENCE_MAX:
            return (f"{name} has {len(teams)} programs. Each conference needs "
                    f"{CONFERENCE_MIN} to {CONFERENCE_MAX}.")
    return None


@app.post("/sessions/{session_id}/dynasty/conferences")
def set_dynasty_alignment(session_id: str, req: DynastyAlignmentRequest):
    """Save a new conference map. It takes effect when the next season starts,
    so the season in progress keeps its conferences."""
    from engine.db import save_dynasty as db_save_dynasty
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    active = {t for conf in dynasty.conferences.values() for t in conf.teams if t not in retired}
    new = {name.strip(): list(teams) for name, teams in req.conferences.items() if name.strip() and teams}
    listed = [t for teams in new.values() for t in teams]
    dupes = sorted({t for t in listed if listed.count(t) > 1})
    if dupes:
        raise HTTPException(status_code=400, detail=f"{dupes[0]} is in more than one conference.")
    unknown = sorted(set(listed) - active)
    if unknown:
        raise HTTPException(status_code=400, detail=f"{unknown[0]} isn't an active program.")
    missing = sorted(active - set(listed))
    if missing:
        raise HTTPException(status_code=400, detail=f"{missing[0]} has no conference.")
    problem = conference_size_problem(new)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    dynasty.pending_alignment = {name: sorted(teams) for name, teams in new.items()}
    db_save_dynasty(dynasty, save_key=session_id)
    return {"saved": True, "applies": "next season", "conferences": len(new)}


def apply_pending_alignment(dynasty) -> bool:
    """Swap in a saved conference map at the season boundary. Programs added
    after it was saved keep their conference; retired ones are left out."""
    from engine.dynasty import Conference
    pending = getattr(dynasty, "pending_alignment", None)
    if not pending:
        return False
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    current = {t: c for c, conf in dynasty.conferences.items() for t in conf.teams}
    new = {c: [t for t in teams if t in current and t not in retired] for c, teams in pending.items()}
    placed = {t for teams in new.values() for t in teams}
    for t, c in current.items():
        if t not in placed and t not in retired:
            new.setdefault(c, []).append(t)
    dynasty.conferences = {c: Conference(name=c, teams=teams) for c, teams in new.items() if teams}
    dynasty.pending_alignment = None
    return True


@app.post("/sessions/{session_id}/dynasty/program/add")
def add_program(session_id: str, req: AddProgramRequest):
    """Add a new program — joins the league at the next start-season (schedule rebuilds)."""
    from engine.dynasty import Conference, TeamHistory
    from engine.db import save_dynasty as db_save_dynasty
    from engine.custom_programs import make_spec
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    try:
        spec = make_spec(
            req.team_name, req.conference, abbreviation=req.abbreviation, mascot=req.mascot,
            city=req.city, state=req.state, program_archetype=req.program_archetype,
            prestige=req.prestige, colors=[req.color1, req.color2],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    name = spec["team_name"]
    if name in dynasty.team_histories or any(name in c.teams for c in dynasty.conferences.values()):
        raise HTTPException(status_code=400, detail=f"'{name}' already exists")
    if spec["conference"] not in dynasty.conferences:
        dynasty.conferences[spec["conference"]] = Conference(name=spec["conference"], teams=[])
    dynasty.conferences[spec["conference"]].teams.append(name)
    dynasty.team_histories[name] = TeamHistory(team_name=name)
    dynasty.team_prestige[name] = spec["prestige"]
    if not hasattr(dynasty, "custom_programs") or dynasty.custom_programs is None:
        dynasty.custom_programs = []
    dynasty.custom_programs.append(spec)
    db_save_dynasty(dynasty, save_key=session_id)
    return {"added": True, "team_name": name, "applies": "next season"}


@app.post("/sessions/{session_id}/dynasty/program/retire")
def retire_program(session_id: str, req: ProgramRequest):
    """Retire (freeze) a program: excluded from future seasons, history preserved.
    Its non-graduating players disperse to active teams at the next start-season."""
    from engine.db import save_dynasty as db_save_dynasty
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    if not hasattr(dynasty, "retired_programs") or dynasty.retired_programs is None:
        dynasty.retired_programs = []
    if req.team == dynasty.coach.team_name:
        raise HTTPException(status_code=400, detail="Cannot retire the human-coached program")
    if req.team not in dynasty.retired_programs:
        dynasty.retired_programs.append(req.team)
        dynasty._pending_retired_dispersal.append(req.team)
    for conf in dynasty.conferences.values():
        if req.team in conf.teams:
            conf.teams.remove(req.team)
    db_save_dynasty(dynasty, save_key=session_id)
    return {"retired": True, "team": req.team, "applies": "next season"}


@app.post("/sessions/{session_id}/dynasty/program/restore")
def restore_program(session_id: str, req: ProgramRequest):
    """Un-retire a program and place it back into a conference."""
    from engine.dynasty import Conference
    from engine.db import save_dynasty as db_save_dynasty
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    retired = getattr(dynasty, "retired_programs", None) or []
    if req.team in retired:
        retired.remove(req.team)
    dynasty.retired_programs = retired
    dynasty._pending_retired_dispersal = [t for t in dynasty._pending_retired_dispersal if t != req.team]
    conf = req.conference or (next(iter(dynasty.conferences), None))
    if conf:
        if conf not in dynasty.conferences:
            dynasty.conferences[conf] = Conference(name=conf, teams=[])
        if req.team not in dynasty.conferences[conf].teams:
            dynasty.conferences[conf].teams.append(req.team)
    db_save_dynasty(dynasty, save_key=session_id)
    return {"restored": True, "team": req.team, "conference": conf}


class TeamMetaRequest(BaseModel):
    city: Optional[str] = None
    state: Optional[str] = None
    prestige: Optional[int] = None
    mascot: Optional[str] = None


@app.patch("/sessions/{session_id}/season/team/{team_name}/meta")
def edit_team_meta(session_id: str, team_name: str, req: TeamMetaRequest):
    """Edit a team's location/prestige/mascot in the live season."""
    season = _require_season(_get_session(session_id))
    team = season.teams.get(team_name)
    if not team:
        raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")
    for field in ("city", "state", "mascot"):
        v = getattr(req, field)
        if v is not None and hasattr(team, field):
            setattr(team, field, v)
    if req.prestige is not None and hasattr(team, "prestige"):
        team.prestige = int(req.prestige)
    return {
        "team": team_name,
        "city": getattr(team, "city", ""),
        "state": getattr(team, "state", ""),
        "prestige": getattr(team, "prestige", 50),
        "mascot": getattr(team, "mascot", ""),
    }


@app.post("/sessions/{session_id}/dynasty/advance")
def dynasty_advance(session_id: str):
    from engine.nil_system import NILProgram, auto_nil_program, generate_nil_budget, assess_retention_risks, estimate_market_tier, compute_team_prestige
    from engine.transfer_portal import TransferPortal, populate_portal
    from engine.recruiting import generate_recruit_class, RecruitingBoard
    from engine.db import save_dynasty as db_save_dynasty
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    season = _require_season(session)

    if session["phase"] not in ("complete",):
        raise HTTPException(status_code=400, detail=f"Cannot advance dynasty in phase '{session['phase']}'. Season must be complete.")

    player_cards = {}
    for t_name, t_obj in season.teams.items():
        player_cards[t_name] = [player_to_card(p, t_name) for p in t_obj.players]

    tracker = session.get("injury_tracker")
    rng = random.Random(dynasty.current_year + 7)

    # DQ decoupled from the sim — no team boosts feed into season advancement.
    dq_team_boosts_map = None
    dynasty.advance_season(season, injury_tracker=tracker, player_cards=player_cards, rng=rng,
                           dq_team_boosts=dq_team_boosts_map, defer_roster_maintenance=True)
    # Coaching carousel: CPU programs fire and hire through the coaching
    # portal, and every coach ages and develops (CCH-04 turnover needs it).
    coaching_result = dynasty.run_coaching_offseason(player_cards, rng=rng)

    year = dynasty.current_year
    prev_year = year - 1
    human_team = dynasty.coach.team_name

    for team_name, history in dynasty.team_histories.items():
        recent_wins = 5
        if prev_year in history.season_records:
            recent_wins = history.season_records[prev_year].get("wins", 5)
        dynasty.team_prestige[team_name] = compute_team_prestige(
            all_time_wins=history.total_wins,
            all_time_losses=history.total_losses,
            championships=history.total_championships,
            recent_wins=recent_wins,
        )

    dq_manager = session.get("dq_manager")
    # DQ decoupled — empty boosts, so the offseason applies no DQ effects.
    dq_boosts = {}
    if dq_manager:
        facilities_boost = dq_boosts.get("facilities", 0)
        if facilities_boost > 0 and human_team in dynasty.team_prestige:
            dynasty.team_prestige[human_team] = min(
                100,
                dynasty.team_prestige[human_team] + int(facilities_boost)
            )

    last_season = dynasty.seasons.get(prev_year, season)
    offseason_player_cards = {}
    for t_name, t_obj in last_season.teams.items():
        offseason_player_cards[t_name] = [player_to_card(p, t_name) for p in t_obj.players]

    # Front office (engine/nil_economy.py): GMs booked, fired and hired,
    # budgets set (the home market now comes from the program's state), and
    # the whisperer: players who want more money ask their GM.
    from engine import nil_economy
    retired_now = set(getattr(dynasty, "retired_programs", []) or [])
    # The old budget roll took two draws per program from the offseason rng.
    # Take them still, so the portal and everything after it are unchanged.
    for team_name in dynasty.team_histories:
        if team_name not in retired_now:
            rng.randint(500_000, 1_000_000)
            rng.uniform(0.90, 1.10)
    front = nil_economy.offseason_open(
        dynasty, {t: c for t, c in offseason_player_cards.items() if t not in retired_now},
        year, last_season)

    retention_risks = []
    if human_team in offseason_player_cards:
        ht_prestige = dynasty.team_prestige.get(human_team, 50)
        sr = dynasty.team_histories.get(human_team)
        hw = sr.season_records.get(prev_year, {}).get("wins", 5) if sr else 5
        from engine.nil_system import RetentionRisk
        retention_bonus = dq_boosts.get("retention", 0)
        retention_risks = assess_retention_risks(
            roster=offseason_player_cards[human_team],
            team_prestige=ht_prestige,
            team_wins=hw,
            rng=rng,
            retention_boost=retention_bonus,
        )

    graduating = {}
    for team_name, cards in offseason_player_cards.items():
        grads = [c.full_name for c in cards if c.year == "Graduate"]
        if grads:
            graduating[team_name] = grads

    team_records = {}
    for team_name in offseason_player_cards:
        sr = dynasty.team_histories.get(team_name)
        if sr:
            rec = sr.season_records.get(prev_year, {"wins": 5, "losses": 5})
            team_records[team_name] = (rec.get("wins", 5), rec.get("losses", 5))
        else:
            team_records[team_name] = (5, 5)

    portal = TransferPortal(year=year)
    # Graduates have exhausted college eligibility; do not sell a transfer
    # that will disappear at finalization.
    from engine.position_staff import retention_bonus as position_retention_bonus
    coaching_retention = {t:position_retention_bonus(s,year) for t,s in dynasty._coaching_staffs.items()}
    # One decision to leave, with its reasons (engine/motivation.py): money
    # comes from the whisperer above, the rest from what each player cares
    # about. The general manager can only answer the money.
    from engine import motivation
    _, leave = motivation.offseason_decisions(
        dynasty, offseason_player_cards, year, last_season,
        team_records=team_records, retention=coaching_retention,
        stay=front.get("franchise_kept") or ())
    populate_portal(portal, {t:[c for c in cards if c.year != "Graduate"]
                             for t,cards in offseason_player_cards.items()},
                    team_records, rng=rng, team_prestige=dynasty.team_prestige,
                    coaching_retention=coaching_retention,
                    money_seekers=front["money_seekers"],
                    player_retention=front["player_retention"],
                    decisions=leave)
    nil_economy.tag_portal(portal, offseason_player_cards)

    # The same actual HS seniors shown on the scouting board enter college.
    from engine.college_feeder import advance_college_feeder
    recruit_pool, hs_walkon_reserve = advance_college_feeder(
        dynasty, year, list(season.teams), include_reserve=True)

    from engine.roster_continuity import COLLEGE_ROSTER_TARGET
    continuing_count = sum(c.year != "Graduate" for c in offseason_player_cards.get(human_team, []))
    recruit_board = RecruitingBoard(team_name=human_team,
                                     scholarships_available=max(0, COLLEGE_ROSTER_TARGET-continuing_count))

    human_nil = dynasty._nil_programs.get(human_team)
    try:
        from engine.db import save_hs_pipeline
        save_hs_pipeline(
            dynasty_name=dynasty.dynasty_name,
            pipeline_data=dynasty._hs_pipeline.to_dict(),
        )
    except Exception:
        pass

    session["offseason"] = {
        "portal": portal,
        "recruit_pool": recruit_pool,
        "hs_walkon_reserve": hs_walkon_reserve,
        "recruit_board": recruit_board,
        "nil_program": human_nil,
        "nil_offers": {},
        "retention_risks": retention_risks,
        "graduating": graduating,
        "prestige": dict(dynasty.team_prestige),
        "phase": "nil",
        "player_cards": offseason_player_cards,
        "dq_boosts": dq_boosts,
        "coaching": {
            "teams_with_changes": len((coaching_result or {}).get("changes", {})),
            "hires": len((coaching_result or {}).get("portal_hires", []) or []),
        },
    }
    session["phase"] = "offseason"
    session["season"] = None
    session["injury_tracker"] = None

    # Persist dynasty after advancing
    db_save_dynasty(dynasty, save_key=session_id)

    return {
        "dynasty": _serialize_dynasty_status(session),
        "offseason_phase": "nil",
        "prestige": {human_team: dynasty.team_prestige.get(human_team, 50)},
        "nil_budget": human_nil.annual_budget if human_nil else 0,
        "retention_risks": [r.to_dict() for r in retention_risks],
        "graduating": graduating.get(human_team, []),
        "portal_entries": len(portal.entries),
        "recruit_pool_size": len(recruit_pool),
    }


@app.post("/sessions/{session_id}/dynasty/front-office/fire-gm")
def dynasty_fire_gm(session_id: str):
    """The head coach fires the general manager. That is the user's only
    say over the front office: the GM's money decisions are their own. A
    replacement comes from the GM market at once."""
    from engine import nil_economy
    from engine.db import save_dynasty as db_save_dynasty
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    team = dynasty.coach.team_name
    season = session.get("season")
    if nil_economy.gm_for(dynasty, team) is None and season is not None:
        nil_economy.ensure(dynasty, nil_economy.rosters_from_season(season), dynasty.current_year, season)
    try:
        result = nil_economy.fire_gm(dynasty, team, dynasty.current_year)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db_save_dynasty(dynasty, save_key=session_id)
    return result


def _between_seasons(session) -> bool:
    """The staff changes window: from the end of the season until the next
    one starts. The AI carousel changes coaches and S&C coaches in that
    window too, and an S&C seat still open when the season starts is
    filled from the market (nil_economy.fill_open_sc)."""
    return session.get("phase") in ("setup", "finalize", "complete", "offseason")


def _front_office_ready(session):
    from engine import nil_economy
    dynasty = _require_dynasty(session)
    season = session.get("season")
    team = dynasty.coach.team_name
    if nil_economy.gm_for(dynasty, team) is None and season is not None:
        nil_economy.ensure(dynasty, nil_economy.rosters_from_season(season), dynasty.current_year, season)
    return dynasty, team


@app.post("/sessions/{session_id}/dynasty/front-office/fire-sc")
def dynasty_fire_sc(session_id: str):
    """The head coach fires the strength and conditioning coach, between
    seasons and once a year. The program owes her buyout from its coaching
    payroll. The seat stays open until the head coach hires a new one."""
    from engine import nil_economy
    from engine.db import save_dynasty as db_save_dynasty
    session = _get_session(session_id)
    dynasty, team = _front_office_ready(session)
    if not _between_seasons(session):
        raise HTTPException(status_code=400, detail="Staff changes wait until the season is over.")
    try:
        result = nil_economy.fire_sc(dynasty, team, dynasty.current_year)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db_save_dynasty(dynasty, save_key=session_id)
    return result


@app.get("/sessions/{session_id}/dynasty/front-office/sc-candidates")
def dynasty_sc_candidates(session_id: str):
    """Who the head coach can hire as strength and conditioning coach, with
    ratings, record and asking salary."""
    from engine import nil_economy, front_office as fo
    session = _get_session(session_id)
    dynasty, team = _front_office_ready(session)
    year = dynasty.current_year
    rows = []
    for r in nil_economy.sc_candidates(dynasty, team, year):
        view = fo.sc_view(r["card"], year)
        rows.append({k: v for k, v in r.items() if k != "card"} | {"sc": view})
    return {"team": team, "year": year, "seat_open": nil_economy.sc_for(dynasty, team) is None,
            "window_open": _between_seasons(session), "candidates": rows}


class ScHireRequest(BaseModel):
    sc_id: str


@app.post("/sessions/{session_id}/dynasty/front-office/hire-sc")
def dynasty_hire_sc(session_id: str, req: ScHireRequest):
    """The head coach hires a strength and conditioning coach into her open
    seat at the coach's asking salary."""
    from engine import nil_economy
    from engine.db import save_dynasty as db_save_dynasty
    session = _get_session(session_id)
    dynasty, team = _front_office_ready(session)
    if not _between_seasons(session):
        raise HTTPException(status_code=400, detail="Staff changes wait until the season is over.")
    try:
        result = nil_economy.hire_sc(dynasty, team, req.sc_id, dynasty.current_year)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    season = session.get("season")
    tracker = session.get("injury_tracker")
    if tracker is not None and season is not None:
        from engine.front_office import sc_recovery_mult
        tracker.team_injury_mult = nil_economy.injury_mults(dynasty, season.teams, dynasty.current_year)
        tracker.team_recovery_mult = {t: sc_recovery_mult(nil_economy.sc_for(dynasty, t)) for t in season.teams}
        season.sc_coaches = {t: nil_economy.sc_for(dynasty, t) for t in season.teams
                             if nil_economy.sc_for(dynasty, t)}
    db_save_dynasty(dynasty, save_key=session_id)
    return result


@app.get("/sessions/{session_id}/dynasty/status")
def dynasty_status(session_id: str):
    session = _get_session(session_id)
    _require_dynasty(session)
    return _serialize_dynasty_status(session)


@app.get("/dynasties")
def list_dynasties_endpoint():
    """List all saved dynasties with display fields (name, coach, team, year)."""
    from engine.db import list_dynasties as db_list_dynasties, load_blob
    from engine import live_saves
    out = []
    live = {m["session_id"]: m for m in live_saves.list_all() if m.get("is_dynasty")}
    for key, meta in live.items():
        # Older live metadata may not have coach fields yet.
        backup = (load_blob("dynasty", key) or {}) if not meta.get("coach_team") else {}
        coach = backup.get("coach", {}) or {}
        out.append({
            "save_key": key,
            "dynasty_name": meta.get("dynasty_name") or meta.get("label"),
            "coach_name": meta.get("coach_name") or coach.get("name", ""),
            "coach_team": meta.get("coach_team") or coach.get("team_name", coach.get("team", "")),
            "current_year": meta.get("dynasty_year"),
            "seasons_played": meta.get("seasons_played", backup.get("seasons_played", len(coach.get("season_records", {}) or {}))),
            "playable": True,
        })
    for meta in db_list_dynasties():
        if meta["save_key"] in live:
            continue
        data = load_blob("dynasty", meta["save_key"]) or {}
        coach = data.get("coach", {}) or {}
        out.append({
            "save_key": meta["save_key"],
            "dynasty_name": data.get("dynasty_name", meta.get("label", meta["save_key"])),
            "coach_name": coach.get("name", ""),
            "coach_team": coach.get("team_name", coach.get("team", "")),
            "current_year": data.get("current_year", 0),
            "seasons_played": data.get("seasons_played", len(coach.get("season_records", {}) or {})),
            "playable": False,
        })
    return {"dynasties": out}


@app.post("/sessions/{session_id}/dynasty/load")
def load_dynasty_endpoint(session_id: str, save_key: str = Query(...)):
    """Load a saved dynasty into the given session."""
    from engine.db import load_dynasty as db_load_dynasty
    session = _get_session(session_id)
    dynasty = db_load_dynasty(save_key=save_key)
    if dynasty is None:
        raise HTTPException(status_code=404, detail=f"No saved dynasty with key '{save_key}'")
    session["dynasty"] = dynasty
    session["phase"] = "setup"
    session["season"] = None
    session["injury_tracker"] = None
    session["human_teams"] = [dynasty.coach.team_name]

    # Restore the HS recruiting pipeline (built from the dynasty's own team
    # data) so the incoming recruit class is scannable right after loading.
    _ensure_hs_pipeline(dynasty)

    return _serialize_dynasty_status(session)


@app.get("/sessions/{session_id}/dynasty/recruiting-pipeline")
def dynasty_recruiting_pipeline(session_id: str, grade: str = "12th", top_n: int = 150):
    """Scan the incoming recruit class for a dynasty — before the offseason.

    Read-only board of HS prospects (default the graduating 12th-grade class
    that feeds college recruiting) with per-grade summary stats.
    """
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    pipeline = _ensure_hs_pipeline(dynasty)
    if pipeline is None:
        return {"summary": {}, "grade": grade, "grades": [], "board": []}
    try:
        summary = pipeline.pipeline_summary()
    except Exception:
        summary = {}
    grades = list(getattr(pipeline, "classes", {}).keys())
    board = pipeline.get_rankings_board(grade, top_n=top_n) if grade in grades else []
    return {
        "dynasty_name": getattr(dynasty, "dynasty_name", ""),
        "year": getattr(dynasty, "current_year", None),
        "summary": summary,
        "grade": grade,
        "grades": grades,
        "board": board,
    }


@app.delete("/dynasties/{save_key}")
def delete_dynasty_endpoint(save_key: str):
    """Delete a saved dynasty."""
    from engine.db import delete_dynasty as db_delete_dynasty
    db_delete_dynasty(save_key=save_key)
    return {"deleted": save_key}


@app.get("/sessions/{session_id}/dynasty/team-histories")
def dynasty_team_histories(session_id: str):
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)

    histories = {}
    for team_name, history in dynasty.team_histories.items():
        histories[team_name] = {
            "team_name": history.team_name,
            "total_wins": history.total_wins,
            "total_losses": history.total_losses,
            "total_championships": history.total_championships,
            "total_playoff_appearances": history.total_playoff_appearances,
            "total_bowl_appearances": getattr(history, 'total_bowl_appearances', 0),
            "total_bowl_wins": getattr(history, 'total_bowl_wins', 0),
            "total_points_for": round(history.total_points_for, 1),
            "total_points_against": round(history.total_points_against, 1),
            "win_percentage": round(history.win_percentage, 4),
            "best_season_wins": history.best_season_wins,
            "best_season_year": history.best_season_year,
            "championship_years": history.championship_years,
            "finalist_years": getattr(history, 'finalist_years', []),
            "final_four_years": getattr(history, 'final_four_years', []),
            "sweet_16_years": getattr(history, 'sweet_16_years', []),
            "conference_title_years": getattr(history, 'conference_title_years', []),
            "season_records": history.season_records,
        }

    return {"team_histories": histories}


@app.get("/sessions/{session_id}/dynasty/awards")
def dynasty_awards(session_id: str):
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)

    awards = {}
    for year, award in dynasty.awards_history.items():
        awards[year] = {
            "year": award.year,
            "champion": award.champion,
            "best_record": award.best_record,
            "highest_scoring": award.highest_scoring,
            "best_defense": award.best_defense,
            "highest_opi": award.highest_opi,
            "most_chaos": award.most_chaos,
            "best_kicking": award.best_kicking,
            "coach_of_year": award.coach_of_year,
            "most_improved": award.most_improved,
            "honors": award.honors,
        }

    return {"awards_history": awards}


@app.get("/sessions/{session_id}/dynasty/record-book")
def dynasty_record_book(session_id: str):
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)

    rb = dynasty.record_book
    return {
        "record_book": {
            "most_wins_season": rb.most_wins_season,
            "most_points_season": rb.most_points_season,
            "best_defense_season": rb.best_defense_season,
            "highest_opi_season": rb.highest_opi_season,
            "most_chaos_season": rb.most_chaos_season,
            "most_championships": rb.most_championships,
            "highest_win_percentage": rb.highest_win_percentage,
            "most_coaching_wins": rb.most_coaching_wins,
            "most_coaching_championships": rb.most_coaching_championships,
        }
    }


@app.get("/sessions/{session_id}/dynasty/coaching-history")
def dynasty_coaching_history(session_id: str):
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)

    history = {}
    for year, data in dynasty.coaching_history.items():
        changes = data.get("changes", {})
        summary = data.get("marketplace_summary", {})
        history[str(year)] = {
            "changes": {
                team: roles for team, roles in changes.items()
            },
            "teams_with_changes": len(changes),
            "marketplace_summary": data.get("portal_summary",summary),
            "portal_hires": data.get("portal_hires",[]),
            "position_staff_additions": data.get("position_staff_additions",[]),
            "position_evaluations": data.get("position_evaluations",{}),
            "alumni_candidates": len(data.get("alumni_candidates",[])),
            "alumni_available": data.get("alumni_available",[]),
            "retirements": [{k:v for k,v in row.items() if k!="card"} | {"name":row.get("card",{}).get("first_name","")+" "+row.get("card",{}).get("last_name","")} for row in data.get("retirements",[])],
        }

    staffs = {}
    coaching_staffs = dynasty._coaching_staffs or {}
    for t_name, staff in coaching_staffs.items():
        hc = staff.get("head_coach") if isinstance(staff, dict) else None
        if hc:
            staffs[t_name] = {
                "hc_name": hc.full_name,
                "hc_classification": hc.classification or "unclassified",
                "hc_overall": hc.overall,
                "hc_seasons": hc.seasons_coached,
                "hc_record": f"{hc.career_wins}-{hc.career_losses}",
            }

    return {"coaching_history": history, "current_staffs": staffs}


@app.get("/sessions/{session_id}/dynasty/graduating-class")
def dynasty_graduating_class(session_id: str):
    """Return all graduating seniors/graduates as a WVL-importable list of PlayerCard dicts."""
    session = _get_session(session_id)
    _require_dynasty(session)

    from engine.player_card import player_to_card

    graduates = []

    # Prefer offseason player_cards (available after season ends)
    offseason = session.get("offseason", {})
    player_cards = offseason.get("player_cards", {})
    if player_cards:
        for team_name, cards in player_cards.items():
            for card in cards:
                if getattr(card, "year", "") in ("Senior", "Graduate"):
                    d = card.to_dict()
                    d["graduating_from"] = team_name
                    graduates.append(d)
    else:
        # Fall back to current season rosters
        season_obj = session.get("season")
        if season_obj:
            for team_name, team in season_obj.teams.items():
                for player in team.players:
                    if getattr(player, "year", "") in ("Senior", "Graduate"):
                        card = player_to_card(player, team_name)
                        d = card.to_dict()
                        d["graduating_from"] = team_name
                        graduates.append(d)

    dynasty = session.get("dynasty")
    year = getattr(dynasty, "year", None) if dynasty else None

    return {"graduates": graduates, "count": len(graduates), "year": year}



def _team_installation_summary(season, team_name: str) -> dict:
    """CCH-04: what a team has installed, for team pages."""
    from engine.team_installation import summarize
    recs = getattr(season, "team_installations", None) or {}
    return summarize(recs.get(team_name))

@app.get("/sessions/{session_id}/team/{team_name}")
def team_roster(session_id: str, team_name: str):
    session = _get_session(session_id)
    season = _require_season(session)

    if team_name not in season.teams:
        raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")

    team = season.teams[team_name]

    tracker = session.get("injury_tracker")
    unavail = set()
    dtd = set()
    if tracker:
        current_week = season.get_last_completed_week()
        unavail = tracker.get_unavailable_names(team_name, current_week)
        dtd = tracker.get_dtd_names(team_name, current_week)

    from engine.draftyqueenz import compute_depth_chart
    depth = compute_depth_chart(team.players, unavailable_names=unavail, dtd_names=dtd)
    depth_rank_map = {}
    depth_status_map = {}
    for pos, entries in depth.items():
        for p, rank, status in entries:
            pname = getattr(p, 'name', '')
            depth_rank_map[pname] = rank
            depth_status_map[pname] = status

    from engine.game_engine import preview_midfield_lines
    line_map = preview_midfield_lines(team, unavail)
    players = []
    for p in team.players:
        d = _serialize_player(p)
        d.update(line_map.get(p.name, {"line": None, "def_specialist": False}))
        d["depth_rank"] = depth_rank_map.get(p.name, 99)
        d["depth_status"] = depth_status_map.get(p.name, "healthy")
        d["redshirt_used"] = getattr(p, "redshirt_used", False)
        d["redshirt_eligible"] = (
            not getattr(p, "redshirt_used", False)
            and getattr(p, "season_games_played", 0) <= 4
            and getattr(p, "year", "") not in ("Graduate", "graduate")
        )
        players.append(d)

    record = season.standings.get(team_name)
    team_record = _serialize_team_record(record) if record else None

    dynasty = session.get("dynasty")
    prestige = None
    if dynasty and hasattr(dynasty, "team_prestige"):
        prestige = dynasty.team_prestige.get(team_name)

    return {
        "team_name": team.name,
        "abbreviation": team.abbreviation,
        "mascot": team.mascot,
        "players": players,
        "record": team_record,
        "prestige": prestige,
        "installation": _team_installation_summary(season, team.name),
    }


@app.get("/sessions/{session_id}/team/{team_name}/schedule")
def team_schedule(session_id: str, team_name: str):
    session = _get_session(session_id)
    season = _require_season(session)

    if team_name not in season.teams:
        raise HTTPException(status_code=404, detail=f"Team '{team_name}' not found")

    games = [g for g in season.schedule if g.home_team == team_name or g.away_team == team_name]
    return {"team": team_name, "games": [_serialize_game(g) for g in games], "count": len(games)}


def _require_offseason(session: dict) -> dict:
    offseason = session.get("offseason")
    if offseason is None or session.get("phase") != "offseason":
        raise HTTPException(status_code=400, detail="No active offseason in this session")
    return offseason


def _serialize_portal_entry(entry: "PortalEntry") -> dict:
    from engine.transfer_portal import PortalEntry  # noqa: F811
    d = entry.get_summary()
    d["position_full"] = d.get("position", "")
    d["position"] = POSITION_TAGS.get(d["position_full"], d["position_full"][:2].upper() if d["position_full"] else "??")
    return d


def _serialize_recruit(recruit: "Recruit") -> dict:
    from engine.recruiting import Recruit  # noqa: F811
    d = recruit.get_visible_attrs()
    d["position_full"] = d.get("position", "")
    d["position"] = POSITION_TAGS.get(d["position_full"], d["position_full"][:2].upper() if d["position_full"] else "??")
    return d


@app.get("/sessions/{session_id}/offseason/status")
def offseason_status(session_id: str):
    session = _get_session(session_id)
    offseason = _require_offseason(session)
    nil_prog = offseason.get("nil_program")
    portal = offseason.get("portal")
    recruit_pool = offseason.get("recruit_pool", [])
    dynasty = session.get("dynasty")
    human_team = dynasty.coach.team_name if dynasty else ""
    transfers_rem = portal.transfers_remaining(human_team) if portal and human_team else -1
    return {
        "phase": offseason["phase"],
        "nil_budget": nil_prog.annual_budget if nil_prog else 0,
        "nil_allocated": nil_prog.total_allocated if nil_prog else 0,
        "portal_count": len(portal.entries) if portal else 0,
        "portal_available": len(portal.get_available()) if portal else 0,
        "recruit_pool_size": len(recruit_pool),
        "retention_risks_count": len(offseason.get("retention_risks", [])),
        "graduating_count": sum(len(v) for v in offseason.get("graduating", {}).values()),
        "transfers_remaining": transfers_rem,
    }


@app.get("/sessions/{session_id}/offseason/nil")
def offseason_nil(session_id: str):
    session = _get_session(session_id)
    offseason = _require_offseason(session)
    nil_prog = offseason.get("nil_program")
    if nil_prog is None:
        raise HTTPException(status_code=400, detail="No NIL program found")
    return nil_prog.get_deal_summary()


@app.post("/sessions/{session_id}/offseason/nil/allocate")
def offseason_nil_allocate(session_id: str, req: NILAllocateRequest):
    session = _get_session(session_id)
    offseason = _require_offseason(session)
    nil_prog = offseason.get("nil_program")
    if nil_prog is None:
        raise HTTPException(status_code=400, detail="No NIL program found")

    # The general manager already split the budget (engine/nil_economy.py).
    # The head coach has no say over the money; this step only moves on.
    dynasty = session.get("dynasty")
    from engine.nil_economy import gm_for
    if dynasty is None or gm_for(dynasty, dynasty.coach.team_name) is None:
        total = req.recruiting_pool + req.portal_pool + req.retention_pool
        if total > nil_prog.annual_budget:
            raise HTTPException(status_code=400, detail=f"Total allocation {total:,.0f} exceeds budget {nil_prog.annual_budget:,.0f}")
        nil_prog.recruiting_pool = req.recruiting_pool
        nil_prog.portal_pool = req.portal_pool
        nil_prog.retention_pool = req.retention_pool

    offseason["phase"] = "portal"

    return {
        "allocated": True,
        "summary": nil_prog.get_deal_summary(),
        "offseason_phase": "portal",
    }


@app.get("/sessions/{session_id}/offseason/portal")
def offseason_portal(
    session_id: str,
    position: Optional[str] = Query(None),
    min_overall: Optional[int] = Query(None),
):
    session = _get_session(session_id)
    offseason = _require_offseason(session)
    portal = offseason.get("portal")
    if portal is None:
        raise HTTPException(status_code=400, detail="No portal found")

    available = portal.get_available()
    indexed = []
    for e in available:
        try:
            global_idx = portal.entries.index(e)
        except ValueError:
            global_idx = -1
        indexed.append((global_idx, e))

    if position:
        pos_upper = position.upper()
        indexed = [(i, e) for i, e in indexed if POSITION_TAGS.get(e.position, e.position[:2].upper()) == pos_upper or position.lower() in e.position.lower()]
    if min_overall is not None:
        indexed = [(i, e) for i, e in indexed if e.overall >= min_overall]

    # How your program looks to each player (engine/motivation.py).
    from engine.transfer_portal import assign_decide_rounds, PORTAL_ROUNDS
    from engine import nil_economy
    world = None
    human_team = ""
    dynasty = session.get("dynasty")
    year = dynasty.current_year if dynasty else 0
    if dynasty is not None:
        assign_decide_rounds(portal, year)
    try:
        from engine import motivation
        human_team = dynasty.coach.team_name
        cards = offseason.get("player_cards") or {}
        world = motivation.portal_world(dynasty, {human_team: cards.get(human_team, [])},
                                        dynasty.current_year, dynasty.seasons.get(dynasty.current_year - 1))
    except Exception:
        world = None
    result_entries = []
    for gi, e in indexed:
        d = _serialize_portal_entry(e)
        d["global_index"] = gi
        d["decide_round"] = getattr(e, "decide_round", None)
        d["offered"] = bool(human_team) and human_team in (e.offers or [])
        d["in_budget"] = True
        if dynasty is not None and human_team:
            try:
                d["in_budget"] = nil_economy.gm_would_pay(dynasty, human_team, e, year)
            except Exception:
                d["in_budget"] = True
        if world is not None and e.origin_team != human_team:
            d["outlook"] = motivation.portal_outlook(e, human_team, world)
            d["starts"] = world.starts(e.overall, e.position, human_team)
        result_entries.append(d)

    money_left = None
    if dynasty is not None and human_team:
        money_left = nil_economy.portal_money_left(dynasty, human_team, year)
    nil_prog = offseason.get("nil_program")
    if money_left is None and nil_prog is not None:
        money_left = nil_prog.portal_remaining
    return {
        "entries": result_entries,
        "total_available": len(indexed),
        "total_entries": len(portal.entries),
        "round": int(offseason.get("portal_round") or 1),
        "rounds": PORTAL_ROUNDS,
        "brief": offseason.get("portal_brief"),
        "log": offseason.get("portal_log") or [],
        "money_left": money_left,
    }


def _human_portal_offer(session: dict, entry, nil_amount: float = 0.0) -> float:
    """Offer from the user's program. The head coach (or the staff the
    portal was handed to) picks the player; the general manager decides
    the money. Returns the NIL amount offered."""
    dynasty = _require_dynasty(session)
    offseason = _require_offseason(session)
    portal = offseason["portal"]
    nil_prog = offseason.get("nil_program")
    human_team = dynasty.coach.team_name
    from engine import nil_economy
    if nil_economy.gm_for(dynasty, human_team) is not None:
        made = sum(1 for e in portal.entries if human_team in (e.offers or []))
        base = (nil_prog.portal_pool if nil_prog else 0.0) * (0.35 if made == 0 else 0.15 / made)
        nil_amount = nil_economy.portal_pricer(dynasty, dynasty.current_year)(human_team, entry, made, base)
    elif nil_prog and nil_amount > nil_prog.portal_remaining:
        raise HTTPException(status_code=400, detail="NIL offer exceeds remaining portal budget")
    if not portal.make_offer(human_team, entry, nil_amount=nil_amount):
        raise HTTPException(status_code=400, detail="Cannot make offer to this player")
    if nil_prog and nil_amount > 0:
        nil_prog.make_deal(
            pool="portal",
            player_id=getattr(entry, "player_id", entry.player_name),
            player_name=entry.player_name,
            amount=nil_amount,
            year=dynasty.current_year,
        )
    return nil_amount


@app.post("/sessions/{session_id}/offseason/portal/offer")
def offseason_portal_offer(session_id: str, req: PortalOfferRequest):
    session = _get_session(session_id)
    _require_dynasty(session)
    offseason = _require_offseason(session)
    portal = offseason.get("portal")
    if portal is None:
        raise HTTPException(status_code=400, detail="No portal found")
    if req.entry_index < 0 or req.entry_index >= len(portal.entries):
        raise HTTPException(status_code=400, detail="Invalid entry index")
    entry = portal.entries[req.entry_index]
    nil_amount = _human_portal_offer(session, entry, req.nil_amount)
    nil_prog = offseason.get("nil_program")
    return {
        "offered": True,
        "nil_amount": nil_amount,
        "player": _serialize_portal_entry(entry),
        "portal_remaining": nil_prog.portal_remaining if nil_prog else 0,
    }


@app.post("/sessions/{session_id}/offseason/portal/commit")
def offseason_portal_commit(session_id: str, req: PortalCommitRequest):
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    offseason = _require_offseason(session)
    portal = offseason.get("portal")
    if portal is None:
        raise HTTPException(status_code=400, detail="No portal found")

    if req.entry_index < 0 or req.entry_index >= len(portal.entries):
        raise HTTPException(status_code=400, detail="Invalid entry index")

    entry = portal.entries[req.entry_index]
    human_team = dynasty.coach.team_name

    # Provide specific error messages
    if entry.committed_to is not None or entry.withdrawn:
        raise HTTPException(status_code=400, detail="This player is no longer available")
    remaining = portal.transfers_remaining(human_team)
    if remaining == 0:
        raise HTTPException(status_code=400, detail="You have reached your transfer cap")
    if getattr(entry, "money_move", False):
        # He left his school for money. He signs only if your GM pays it.
        from engine import nil_economy
        paid = nil_economy.gm_will_pay(dynasty, human_team, entry, dynasty.current_year)
        if paid is None:
            raise HTTPException(status_code=400, detail=(
                f"Your general manager will not pay the {nil_economy.fmt(entry.asking)} "
                f"{entry.player_name} is asking."))
        entry.nil_offers[human_team] = paid

    success = portal.instant_commit(human_team, entry)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot commit this player")

    transfers_left = portal.transfers_remaining(human_team)
    return {
        "committed": True,
        "player": _serialize_portal_entry(entry),
        "transfers_remaining": transfers_left,
    }


class PortalBriefRequest(BaseModel):
    """Hand the portal to staff: they make offers each round."""
    by: str = ""                 # "gm" or "coach"; empty turns it off
    positions: List[str] = []    # short tags; empty means any position
    min_overall: int = 0
    starters_only: bool = True
    per_round: int = 2


def _portal_world(session: dict):
    """What every school looks like to portal players, with the transfers
    already made moved onto their new depth charts."""
    from engine import motivation
    dynasty = session["dynasty"]
    offseason = session["offseason"]
    year = dynasty.current_year
    world = motivation.portal_world(dynasty, offseason.get("player_cards") or {}, year,
                                    dynasty.seasons.get(year - 1))
    for e in offseason["portal"].entries:
        if e.committed_to and e.committed_to != e.origin_team:
            world.remove(e.origin_team, e.position, e.overall)
            world.add(e.committed_to, e.position, e.overall,
                      young=e.player_card.year in ("Freshman", "Sophomore"))
    return world


def _staff_portal_offers(session: dict, world) -> List[str]:
    """The staff the portal was handed to make this round's offers from the
    brief. The head coach's pick is fit first: would she start, does she
    fit the scheme. The GM's pick is value first: rating and potential
    for the money, and never a player the GM won't pay. Returns names."""
    from engine import nil_economy
    dynasty = session["dynasty"]
    offseason = session["offseason"]
    brief = offseason.get("portal_brief") or {}
    if brief.get("by") not in ("gm", "coach"):
        return []
    portal = offseason["portal"]
    team = dynasty.coach.team_name
    year = dynasty.current_year
    room = portal.transfers_remaining(team)
    pending = sum(1 for e in portal.get_available() if team in e.offers)
    k = int(brief.get("per_round") or 0)
    if room >= 0:
        k = min(k, max(0, room - pending))
    if k <= 0:
        return []
    positions = set(brief.get("positions") or [])
    cands = []
    for e in portal.get_available():
        if e.origin_team == team or team in e.offers:
            continue
        tag = POSITION_TAGS.get(e.position, e.position[:2].upper())
        if positions and tag not in positions:
            continue
        if e.overall < int(brief.get("min_overall") or 0):
            continue
        starts = world.starts(e.overall, e.position, team)
        if brief.get("starters_only", True) and not starts:
            continue
        if not nil_economy.gm_would_pay(dynasty, team, e, year):
            continue
        if brief["by"] == "coach":
            score = e.overall + (20 if starts else 0) + (world.scheme(e.player_card, team) - 50.0) * 0.15
        else:
            score = (e.overall + 3 * (e.player_card.potential or 0)
                     + (3 if e.player_card.year in ("Freshman", "Sophomore") else 0)
                     - (e.asking or 0) / 50_000)
        cands.append((score, e.player_name, e))
    cands.sort(key=lambda x: (-x[0], x[1]))
    made = []
    for _, _, e in cands[:k]:
        try:
            _human_portal_offer(session, e)
            made.append(e.player_name)
        except HTTPException:
            continue
    return made


def _portal_round(session: dict) -> dict:
    """Play one round of the portal, the way a free agency stage plays:
    staff offers from your brief, the other programs offer, then the
    players whose round it is choose. The last round settles everyone who
    holds an offer, then the players nobody offered are drafted."""
    from engine.transfer_portal import (auto_portal_offers, assign_decide_rounds, later_round_offers,
                                        portal_draft, PORTAL_ROUNDS)
    from engine import nil_economy
    dynasty = _require_dynasty(session)
    offseason = _require_offseason(session)
    portal = offseason.get("portal")
    if portal is None or offseason.get("phase") != "portal":
        raise HTTPException(status_code=400, detail="The portal is not open")
    human_team = dynasty.coach.team_name
    year = dynasty.current_year
    r = int(offseason.get("portal_round") or 1)
    assign_decide_rounds(portal, year)
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    ai_teams = [t for t in dynasty.team_histories if t != human_team and t not in retired]
    team_regions = dynasty._estimate_team_regions()
    pricer = nil_economy.portal_pricer(dynasty, year)
    world = _portal_world(session)
    before = len(portal.transfers_completed)
    staff = _staff_portal_offers(session, world)

    budgets = offseason.get("portal_budgets") or {}
    if r == 1:
        rng = random.Random(year + 11)
        for team_name in ai_teams:
            nil_prog = dynasty._nil_programs.get(team_name)
            budgets[team_name] = nil_prog.portal_pool if nil_prog else 150_000
            auto_portal_offers(
                portal=portal, team_name=team_name,
                team_prestige=dynasty.team_prestige.get(team_name, 50),
                needs=["Viper", "Halfback", "Lineman"], nil_budget=budgets[team_name],
                max_targets=4, rng=rng,
                coaching_staff=(dynasty._coaching_staffs or {}).get(team_name),
                pricer=pricer, world=world)
        offseason["portal_budgets"] = budgets
        # GMs with money left go after players who left their school for money.
        nil_economy.gm_money_offers(dynasty, portal, offseason.get("player_cards") or {},
                                    year, skip={human_team} | retired)
        # Boosters at the smaller programs go after one franchise player each.
        nil_economy.franchise_portal_offers(dynasty, portal, year, world, human=human_team)
    else:
        rng = later_round_offers(portal, ai_teams, world, dynasty.team_prestige, year, r,
                                 pricer=pricer, staffs=dynasty._coaching_staffs, budgets=budgets)

    for entry in portal.entries:
        entry.offers = [t for t in entry.offers if t not in retired]
        entry.nil_offers = {t: v for t, v in entry.nil_offers.items() if t not in retired}

    last = r >= PORTAL_ROUNDS
    portal.resolve_all(team_prestige=dynasty.team_prestige, team_regions=team_regions,
                       rng=random.Random(f"portal-resolve:{year}:{r}"), world=world,
                       ready=None if last else (lambda e: (getattr(e, "decide_round", 1) or 1) <= r))
    new = portal.transfers_completed[before:]
    names = {t["player"] for t in new}
    report = {
        "round": r,
        "signed": len(new),
        "yours": [t for t in new if t["to"] == human_team],
        "lost": [{"player": e.player_name, "to": e.committed_to} for e in portal.entries
                 if e.player_name in names and e.committed_to != human_team and human_team in e.offers],
        "staff_offers": staff,
        "best": sorted(new, key=lambda t: -t["overall"])[:5],
    }
    if last:
        portal_draft(portal, ai_teams, world, dynasty.team_prestige, skip={human_team})
        nil_economy.record_portal(dynasty, portal, year, world=world)
        offseason["phase"] = "recruiting"
    else:
        offseason["portal_round"] = r + 1
    offseason.setdefault("portal_log", []).append(report)
    return report


@app.post("/sessions/{session_id}/offseason/portal/round")
def offseason_portal_round(session_id: str):
    """Play the next round of the portal."""
    session = _get_session(session_id)
    report = _portal_round(session)
    return {"report": report, "offseason_phase": session["offseason"]["phase"],
            "portal_round": session["offseason"].get("portal_round")}


@app.post("/sessions/{session_id}/offseason/portal/brief")
def offseason_portal_brief(session_id: str, req: PortalBriefRequest):
    """Hand the portal to the GM or the head coach, or take it back."""
    session = _get_session(session_id)
    _require_dynasty(session)
    offseason = _require_offseason(session)
    if req.by not in ("gm", "coach"):
        offseason["portal_brief"] = None
        return {"brief": None}
    brief = {"by": req.by, "positions": [p.upper() for p in req.positions if p],
             "min_overall": max(0, min(99, int(req.min_overall))), "starters_only": bool(req.starters_only),
             "per_round": max(1, min(6, int(req.per_round)))}
    offseason["portal_brief"] = brief
    return {"brief": brief}


@app.post("/sessions/{session_id}/offseason/portal/resolve")
def offseason_portal_resolve(session_id: str):
    """Play every round left in the portal."""
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    offseason = _require_offseason(session)
    if offseason.get("portal") is None:
        raise HTTPException(status_code=400, detail="No portal found")
    while offseason.get("phase") == "portal":
        _portal_round(session)
    portal = offseason["portal"]
    human_team = dynasty.coach.team_name
    human_transfers = [e for e in portal.entries
                       if e.committed_to == human_team and e.origin_team != human_team]
    return {
        "resolved": True,
        "total_transfers": len(portal.transfers_completed),
        "human_transfers": [_serialize_portal_entry(e) for e in human_transfers],
        "all_transfers": portal.get_class_summary(),
        "offseason_phase": "recruiting",
    }



# League-wide commissioner recruiting. The active coach never changes.
class MarketRecruitAction(BaseModel):
    team: str
    action: str
    recruit_id: str = ""
    region: str = ""
    level: str = "basic"
    nil: float = 0.0
    auto_fill: bool = True


def _commissioner_market_context(session, team=None):
    from engine.roster_continuity import projected_rosters, COLLEGE_ROSTER_TARGET
    from engine import commissioner_recruiting as market
    dynasty = _require_dynasty(session)
    off = _require_offseason(session)
    if off.get("phase") != "recruiting":
        raise HTTPException(409, "The recruiting market is not open.")
    try:
        rosters = projected_rosters(off.get("player_cards", {}), off.get("portal"))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    schools = sorted(t for t in rosters if t not in retired and t in dynasty._nil_programs)
    if not schools:
        raise HTTPException(409, "No active programs have recruiting allocations.")
    team = team or (dynasty.coach.team_name if dynasty.coach.team_name in schools else schools[0])
    if team not in schools:
        raise HTTPException(404, "Unknown or inactive program.")
    overrides = len({r.recruit_id for r in off.get("manual_signings", {}).get(team, [])})
    vacancies = max(0, COLLEGE_ROSTER_TARGET - len(rosters[team]) - overrides)
    return dynasty, off, team, schools, vacancies, market


@app.get("/sessions/{session_id}/offseason/recruiting/market")
def commissioner_recruiting_market(session_id: str, team: Optional[str] = None,
                                  region: str = "international", country: str = "",
                                  position: str = "", search: str = "", targets: bool = False,
                                  page: int = 1):
    from scripts.feeder_markets import FEEDER_MARKETS, COUNTRY_BY_CODE
    from engine.international_recruiting import is_international
    from engine.recruiting import recruit_country
    from engine import motivation
    from engine.roster_continuity import projected_rosters
    dynasty, off, team, schools, vacancies, market = _commissioner_market_context(_get_session(session_id), team)
    year = dynasty.current_year
    plan = market.plan_for(dynasty, year, team)
    budget, annual = market.program_budget(dynasty, team)
    from engine.nil_economy import PLAYER_CAP
    from collections import Counter
    pool = [r for r in off.get("recruit_pool", []) if not r.signed and not r.committed_to]
    counts = Counter(r.region for r in pool if is_international(r))
    country_counts = Counter(recruit_country(r.region, r.hometown) for r in pool if is_international(r))
    market_labels = {"irish_european": "Ireland", "uk_european": "Britain / Northern Ireland",
                     "australian": "Australia", "new_zealand": "New Zealand",
                     "canadian_english": "English Canada", "canadian_french": "Francophone Canada",
                     "fijian": "Fiji", "samoan": "Samoa", "tongan": "Tonga",
                     "south_african": "South Africa", "caribbean": "Caribbean",
                     "melanesian": "Papua New Guinea, Solomon Islands and Vanuatu",
                     "cook_islands_niue": "Cook Islands and Niue", "kenyan": "Kenya",
                     "ugandan": "Uganda", "ghanaian": "Ghana", "nigerian": "Nigeria",
                     "maltese": "Malta", "hong_kong": "Hong Kong"}
    network = market.networks(dynasty, team)
    markets = [{"region": k, "label": market_labels.get(k, k.replace("_", " ").title()),
                "count": counts[k], "open": k in plan["markets"],
                "network": network.get(k, 0),
                "cost": market.KNOWN_MARKET_COST if network.get(k, 0) else market.MARKET_COST}
               for k in FEEDER_MARKETS]
    previous_season = dynasty.seasons.get(year - 1)
    rosters = projected_rosters(off.get("player_cards", {}), off.get("portal"))
    world = motivation.World.build(dynasty, {team: rosters[team]}, year, previous_season)
    query = search.strip().casefold()
    rows = []
    for r in pool:
        international = is_international(r)
        if region == "international" and not international:
            continue
        if region == "domestic" and international:
            continue
        if region not in ("all", "international", "domestic") and r.region != region:
            continue
        if country and recruit_country(r.region, r.hometown) != country:
            continue
        if position and position != r.position:
            continue
        if targets and r.recruit_id not in plan["offers"]:
            continue
        if query and query not in (r.full_name + " " + r.hometown).casefold():
            continue
        rows.append(r)
    rows.sort(key=lambda r: (-r.stars, r.full_name.casefold(), r.recruit_id))
    total = len(rows)
    pages = max(1, (total + 49) // 50)
    page = min(pages, max(1, page))
    visible = []
    for r in rows[(page-1)*50:page*50]:
        report = plan["reports"].get(r.recruit_id, {})
        visible.append({"id": r.recruit_id, "name": r.full_name, "position": r.position,
                        "hometown": r.hometown, "country": recruit_country(r.region, r.hometown),
                        "region": r.region, "stars": r.stars, "school": r.high_school,
                        "international": is_international(r),
                        "accessible": not is_international(r) or r.region in plan["markets"],
                        "report": report.get("report", {}), "level": report.get("level", "none"),
                        "offer": plan["offers"].get(r.recruit_id),
                        "outlook": motivation.recruit_outlook(r, team, world)})
    return {"team": team, "schools": schools, "year": year, "vacancies": vacancies,
            "budget": budget, "annual_budget": annual, "reserved": market.reserved(plan),
            "remaining": max(0, budget - market.reserved(plan)),
            "nil_limit": int(PLAYER_CAP * annual),
            "points": market.SCOUT_POINTS - plan["scouting_spent"], "markets": markets,
            "countries": sorted(country_counts), "positions": sorted({r.position for r in pool}),
            "recruits": visible, "total": total, "page": page, "pages": pages,
            "offer_count": len(plan["offers"]), "auto_fill": plan.get("auto_fill", True),
            "international_count": sum(counts.values()), "domestic_count": len(pool)-sum(counts.values()),
            "region": region, "country": country, "position": position,
            "search": search, "targets": targets}


@app.post("/sessions/{session_id}/offseason/recruiting/market")
def commissioner_recruiting_action(session_id: str, req: MarketRecruitAction):
    dynasty, off, team, _, vacancies, market = _commissioner_market_context(_get_session(session_id), req.team)
    year = dynasty.current_year
    try:
        if req.action == "territory":
            market.open_market(dynasty, year, team, req.region)
        elif req.action == "auto_fill":
            market.plan_for(dynasty, year, team, create=True)["auto_fill"] = req.auto_fill
        elif req.action == "withdraw":
            market.withdraw(dynasty, year, team, req.recruit_id)
        elif req.action in ("scout", "offer"):
            recruit = next((r for r in off.get("recruit_pool", []) if r.recruit_id == req.recruit_id), None)
            if recruit is None or recruit.signed or recruit.committed_to:
                raise ValueError("Recruit unavailable.")
            if req.action == "scout":
                from engine.position_staff import scouting_error
                staff = dynasty._coaching_staffs.get(team, {})
                market.scout(dynasty, year, team, recruit, req.level,
                             scouting_error=scouting_error(staff, recruit.position))
            else:
                market.set_offer(dynasty, year, team, recruit, req.nil, vacancies)
        else:
            raise ValueError("Unknown recruiting action.")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"team": team, "updated": True}


@app.get("/sessions/{session_id}/offseason/recruiting")
def offseason_recruiting(session_id: str):
    session = _get_session(session_id)
    offseason = _require_offseason(session)
    recruit_pool = offseason.get("recruit_pool", [])
    recruit_board = offseason.get("recruit_board")

    # How your program looks to each recruit (engine/motivation.py).
    world = None
    try:
        from engine import motivation
        from engine.roster_continuity import projected_rosters
        dynasty = session.get("dynasty")
        human_team = dynasty.coach.team_name
        cards = offseason.get("player_cards") or {}
        mine = projected_rosters({human_team: cards.get(human_team, [])}, None)
        for e in getattr(offseason.get("portal"), "entries", []) or []:
            if e.committed_to == human_team and e.origin_team != human_team:
                mine[human_team].append(e.player_card)
        left = {id(e.player_card) for e in getattr(offseason.get("portal"), "entries", []) or []
                if e.origin_team == human_team and e.committed_to and e.committed_to != human_team}
        world = motivation.World.build(dynasty, mine, dynasty.current_year,
                                       dynasty.seasons.get(dynasty.current_year - 1))
    except Exception:
        world = None
    available = []
    for idx, r in enumerate(recruit_pool):
        if r.committed_to is None and not r.signed:
            d = _serialize_recruit(r)
            d["pool_index"] = idx
            if world is not None:
                d["outlook"] = motivation.recruit_outlook(r, human_team, world)
            available.append(d)

    return {
        "recruits": available,
        "total_available": len(available),
        "total_pool": len(recruit_pool),
        "board": recruit_board.to_dict() if recruit_board else None,
    }


@app.post("/sessions/{session_id}/offseason/recruiting/scout")
def offseason_recruiting_scout(session_id: str, req: ScoutRequest):
    session = _get_session(session_id)
    offseason = _require_offseason(session)
    recruit_pool = offseason.get("recruit_pool", [])
    recruit_board = offseason.get("recruit_board")

    if recruit_board is None:
        raise HTTPException(status_code=400, detail="No recruiting board found")
    if req.recruit_index < 0 or req.recruit_index >= len(recruit_pool):
        raise HTTPException(status_code=400, detail="Invalid recruit index")

    recruit = recruit_pool[req.recruit_index]
    from engine.position_staff import scouting_error
    dynasty = _require_dynasty(session)
    staff = dynasty._coaching_staffs.get(dynasty.coach.team_name,{})
    result = recruit_board.scout(recruit, level=req.level, scouting_error=scouting_error(staff,recruit.position))
    if result is None:
        raise HTTPException(status_code=400, detail="Not enough scouting points")

    return {
        "scouted": True,
        "recruit": result,
        "scouting_points_remaining": recruit_board.scouting_points,
    }


@app.post("/sessions/{session_id}/offseason/recruiting/offer")
def offseason_recruiting_offer(session_id: str, req: RecruitOfferRequest):
    session = _get_session(session_id)
    offseason = _require_offseason(session)
    recruit_pool = offseason.get("recruit_pool", [])
    recruit_board = offseason.get("recruit_board")

    if recruit_board is None:
        raise HTTPException(status_code=400, detail="No recruiting board found")
    if req.recruit_index < 0 or req.recruit_index >= len(recruit_pool):
        raise HTTPException(status_code=400, detail="Invalid recruit index")

    recruit = recruit_pool[req.recruit_index]
    success = recruit_board.offer(recruit)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot offer this recruit (at limit, already offered, or recruit committed)")

    return {
        "offered": True,
        "recruit": _serialize_recruit(recruit),
        "offers_made": len(recruit_board.offered),
        "max_offers": recruit_board.max_offers,
    }


# ─── Recruit editor / direct assignment (commissioner) ───────────
_EDITABLE_RECRUIT_FIELDS = {
    "first_name", "last_name", "position", "region", "hometown", "high_school",
    "height", "weight", "stars",
    "true_speed", "true_stamina", "true_agility", "true_power", "true_awareness",
    "true_hands", "true_kicking", "true_kick_power", "true_kick_accuracy",
    "true_lateral_skill", "true_tackling", "true_potential", "true_development",
    "field_intelligence", "coachability", "gpa", "sat_score",
}


class EditRecruitRequest(BaseModel):
    fields: Dict[str, object]


class AssignRecruitRequest(BaseModel):
    recruit_index: int
    team: str


@app.patch("/sessions/{session_id}/offseason/recruiting/{recruit_index}")
def edit_recruit(session_id: str, recruit_index: int, req: EditRecruitRequest):
    """Edit a recruit's name/attributes/stars in the session's recruit pool."""
    session = _get_session(session_id)
    offseason = _require_offseason(session)
    recruit_pool = offseason.get("recruit_pool", [])
    if recruit_index < 0 or recruit_index >= len(recruit_pool):
        raise HTTPException(status_code=400, detail="Invalid recruit index")
    recruit = recruit_pool[recruit_index]
    applied = []
    for k, v in req.fields.items():
        if k in _EDITABLE_RECRUIT_FIELDS and hasattr(recruit, k):
            try:
                setattr(recruit, k, v)
                applied.append(k)
            except Exception:
                pass
    return {"updated": applied, "recruit": _serialize_recruit(recruit)}


@app.post("/sessions/{session_id}/offseason/recruiting/assign")
def assign_recruit(session_id: str, req: AssignRecruitRequest):
    """Directly assign (sign) a recruit to any team — the in-session, roster-landing
    replacement for the disconnected /stats commissioner force-sign.

    Routes through offseason['manual_signings'], which offseason/complete also
    promotes to rosters, so it survives resolve() overwriting _pending_signed_recruits.
    """
    session = _get_session(session_id)
    offseason = _require_offseason(session)
    recruit_pool = offseason.get("recruit_pool", [])
    if req.recruit_index < 0 or req.recruit_index >= len(recruit_pool):
        raise HTTPException(status_code=400, detail="Invalid recruit index")
    _, _, _, _, vacancies, _ = _commissioner_market_context(session, req.team)
    if vacancies <= 0:
        raise HTTPException(409, "This program has no open roster places.")
    recruit = recruit_pool[req.recruit_index]
    if recruit.signed or recruit.committed_to:
        raise HTTPException(409, "Recruit already committed.")
    recruit.committed_to = req.team
    recruit.signed = True
    if hasattr(recruit, "status"):
        recruit.status = "signed"
    if hasattr(recruit, "signing_phase"):
        recruit.signing_phase = "override"
    manual = offseason.setdefault("manual_signings", {})
    manual.setdefault(req.team, []).append(recruit)
    return {"assigned": True, "team": req.team, "recruit": _serialize_recruit(recruit)}


@app.post("/sessions/{session_id}/offseason/recruiting/resolve")
def offseason_recruiting_resolve(session_id: str):
    from engine.recruiting import auto_recruit_team, simulate_phased_signing
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    offseason = _require_offseason(session)
    recruit_pool = offseason.get("recruit_pool", [])
    recruit_board = offseason.get("recruit_board")
    if offseason.get("phase") != "recruiting":
        raise HTTPException(409, "Recruiting is already closed.")

    if recruit_board is None:
        raise HTTPException(status_code=400, detail="No recruiting board found")

    human_team = dynasty.coach.team_name
    year = dynasty.current_year
    rng = random.Random(year + 13)
    team_regions = dynasty._estimate_team_regions()

    boards = {human_team: recruit_board}
    all_nil = {human_team: offseason.get("nil_offers", {})}
    from engine import nil_economy, commissioner_recruiting as market
    if not all_nil[human_team] and nil_economy.gm_for(dynasty, human_team) is not None:
        # The head coach chose the recruits; the general manager prices them.
        human_prog = dynasty._nil_programs.get(human_team)
        offered = set(recruit_board.offered)
        all_nil[human_team] = nil_economy.gm_recruit_offers(
            dynasty, human_team, [r for r in recruit_pool if r.recruit_id in offered],
            recruit_board.scholarships_available, human_prog.recruiting_pool if human_prog else 0.0)

    graduating = offseason.get("graduating", {})
    portal = offseason.get("portal")

    from engine.roster_continuity import projected_rosters, COLLEGE_ROSTER_TARGET
    try:
        player_cards = projected_rosters(offseason.get("player_cards", {}), portal)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    human_overrides = len({r.recruit_id for r in offseason.get("manual_signings", {}).get(human_team, [])})
    recruit_board.scholarships_available = max(0, COLLEGE_ROSTER_TARGET-len(player_cards.get(human_team, []))-human_overrides)
    team_rosters: Dict[str, list] = {}
    for tn, cards in player_cards.items():
        team_rosters[tn] = [{"position": getattr(c, "position", ""), "overall": c.overall,
                             "year": getattr(c, "year", "")} for c in cards]

    previous_season = dynasty.seasons.get(year - 1)
    from engine.coach_school_continuity import planned_schools
    team_style_configs = {**(getattr(previous_season, "style_configs", {}) or {}),
                          **planned_schools(dynasty, year)}
    retired = set(getattr(dynasty, "retired_programs", []) or [])
    # What every school looks like to a recruit: distance from home, scheme
    # fit and the depth chart she would join (engine/motivation.py).
    from engine import motivation
    world = motivation.World.build(
        dynasty, {t: r for t, r in team_rosters.items() if t not in retired}, year,
        previous_season, style_configs=team_style_configs)
    for team_name in player_cards:
        if team_name in retired:
            continue
        # The legacy coach board remains supported; otherwise the coach school
        # is automated like every other program.
        if team_name == human_team and recruit_board.offered:
            continue
        prestige = dynasty.team_prestige.get(team_name, 50)
        nil_prog = dynasty._nil_programs.get(team_name)
        nil_budget = nil_prog.recruiting_pool if nil_prog else 300_000

        # Count real vacancies after graduation and confirmed transfers,
        # not the old minimum six / extra four scholarships formula.
        overrides = len({r.recruit_id for r in offseason.get("manual_signings", {}).get(team_name, [])})
        open_spots = max(0, COLLEGE_ROSTER_TARGET - len(player_cards.get(team_name, [])) - overrides)

        board, nil = auto_recruit_team(
            team_name=team_name,
            pool=recruit_pool,
            team_prestige=prestige,
            team_region=team_regions.get(team_name, "midwest"),
            scholarships=open_spots,
            nil_budget=nil_budget,
            rng=rng,
            current_roster=team_rosters.get(team_name),
            coaching_staff=(dynasty._coaching_staffs or {}).get(team_name),
            style_config=team_style_configs.get(team_name),
            world=world,
            recruiting_network=market.networks(dynasty, team_name),
        )
        boards[team_name] = board
        all_nil[team_name] = nil

    recruiting_prestige = {t: dynasty.team_prestige.get(t, 50) for t in boards}
    dq_boosts_off = offseason.get("dq_boosts", {})
    recruit_boost = dq_boosts_off.get("recruiting", 0)
    if recruit_boost > 0 and human_team in recruiting_prestige:
        recruiting_prestige[human_team] = min(
            100, recruiting_prestige[human_team] + int(recruit_boost)
        )
    recruit_nil_boost = dq_boosts_off.get("nil_topup", 0)
    if recruit_nil_boost > 0:
        human_nil_prog = dynasty._nil_programs.get(human_team)
        if human_nil_prog:
            human_nil_prog.recruiting_pool += int(recruit_nil_boost * 0.3)

    budgets = {t: market.program_budget(dynasty, t)[0] if t in dynasty._nil_programs else 0 for t in boards}
    try:
        all_nil = market.merge_funding(dynasty, year, recruit_pool, boards, all_nil, budgets)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

    # Boosters at the smaller programs raise one NIL offer each for a franchise player.
    nil_economy.franchise_recruit_offers(dynasty, boards, all_nil, recruit_pool, year, world)

    # Phased signing so the Signing Day Tracker has early/regular/post-bowl data.
    phased = simulate_phased_signing(
        pool=recruit_pool,
        team_boards=boards,
        team_prestige=recruiting_prestige,
        team_regions=team_regions,
        nil_offers=all_nil,
        rng=rng,
        team_rosters=team_rosters if team_rosters else None,
        world=world,
    )
    signed = phased["signed_by_team"]
    nil_economy.record_signings(dynasty, signed, all_nil, year)

    rankings_tuples = []
    for team, recruits in signed.items():
        scholarship = [r for r in recruits if not getattr(r, "is_walkon", False)]
        if scholarship:
            avg = sum(r.stars for r in scholarship) / len(scholarship)
            rankings_tuples.append((team, round(avg, 2), len(scholarship)))
    rankings_tuples.sort(key=lambda x: (-x[1], -x[2]))
    rankings = [
        {"team": t, "avg_stars": s, "count": c} for (t, s, c) in rankings_tuples
    ]

    # Persist so the stats-site Signing Day Tracker can read this year's data.
    dynasty.recruiting_history[year] = {
        "class_rankings": rankings_tuples,
        "signed_count": {t: len(r) for t, r in signed.items()},
        "pool_size": len(recruit_pool),
        "signing_log": phased.get("signing_log", []),
        "phase_summary": phased.get("phase_summary", {}),
        "walkons": {},
        "recruits": __import__("engine.recruiting", fromlist=["class_record"]).class_record(recruit_pool, signed),
    }
    dynasty._last_recruit_pool = recruit_pool
    dynasty._pending_signed_recruits = signed

    offseason["phase"] = "ready"

    human_signed = signed.get(human_team, [])
    return {
        "resolved": True,
        "class_rankings": rankings,
        "human_signed": [_serialize_recruit(r) for r in human_signed],
        "human_signed_count": len(human_signed),
        "total_signed": sum(len(v) for v in signed.values()),
        "offseason_phase": "ready",
        "phase_summary": phased.get("phase_summary", {}),
    }


@app.post("/sessions/{session_id}/offseason/complete")
def offseason_complete(session_id: str):
    from engine.db import save_dynasty as db_save_dynasty
    from engine.player_card import card_to_player
    session = _get_session(session_id)
    dynasty = _require_dynasty(session)
    offseason = _require_offseason(session)

    # ── Persist roster state for next season ──
    # Apply portal transfers, drop graduates, and add signed recruits to
    # player_cards so dynasty_start_season() rebuilds next year's teams from
    # the developed/promoted rosters instead of loading freshmen from disk.
    from engine.roster_continuity import projected_rosters, fill_college_roster_gaps
    try:
        player_cards = projected_rosters(offseason.get("player_cards", {}), offseason.get("portal"))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if player_cards:
        used = {c.player_id for cards in player_cards.values() for c in cards}
        def _land(team_name, recruits):
            if team_name not in player_cards:
                return
            roster = player_cards[team_name]
            for recruit in recruits:
                if recruit.recruit_id in used:
                    continue
                used.add(recruit.recruit_id)
                roster.append(recruit.to_player_card(team_name))

        for team_name, recruits in (getattr(dynasty, "_pending_signed_recruits", None) or {}).items():
            _land(team_name, recruits)
        for team_name, recruits in offseason.get("manual_signings", {}).items():
            _land(team_name, recruits)

        walkons = fill_college_roster_gaps(
            player_cards, offseason.get("recruit_pool", []), dynasty.current_year,
            random.Random(dynasty.current_year + 19),
            reserve_pool=offseason.get("hs_walkon_reserve", []))
        history = dynasty.recruiting_history.setdefault(dynasty.current_year, {})
        history["walkons"] = {t:len(rows) for t,rows in walkons.items()}
        history["walkon_details"] = walkons
        # Keep signed reserve players discoverable in the recruiting profile
        # after graduation, without putting thousands of unsigned reserves
        # into the public signing pool.
        used_reserves = [r for r in offseason.get("hs_walkon_reserve", []) if r.signed]
        if used_reserves:
            dynasty._last_recruit_pool = list(dynasty._last_recruit_pool or []) + used_reserves
        dynasty._pending_signed_recruits = None
        dynasty._next_season_rosters = {t:[c.to_dict() for c in cards]
                                         for t,cards in player_cards.items()}

    session.pop("offseason", None)
    session["phase"] = "setup"

    # Persist dynasty after offseason completes
    db_save_dynasty(dynasty, save_key=session_id)

    return _serialize_dynasty_status(session)


@app.post("/sessions/{session_id}/season/portal/generate")
def season_portal_generate(
    session_id: str,
    req: SeasonPortalGenerateRequest = SeasonPortalGenerateRequest(),
):
    from engine.transfer_portal import estimate_prestige_from_roster, generate_quick_portal
    size = req.size
    human_team = req.human_team
    session = _get_session(session_id)
    season = _require_season(session)

    team_names = list(season.teams.keys())
    rng = random.Random()

    prestige = 0
    if human_team and human_team in season.teams:
        prestige = estimate_prestige_from_roster(season.teams[human_team].players)
        session["portal_human_team"] = human_team
    else:
        human_teams = session.get("human_teams", [])
        if human_teams:
            ht = human_teams[0]
            if ht in season.teams:
                prestige = estimate_prestige_from_roster(season.teams[ht].players)
                session["portal_human_team"] = ht

    portal = generate_quick_portal(
        team_names=team_names, year=2027, size=size,
        prestige=prestige, rng=rng,
    )
    session["quick_portal"] = portal
    session["phase"] = "portal"

    remaining = portal.transfers_remaining(session.get("portal_human_team", ""))

    entries_serialized = []
    for i, e in enumerate(portal.entries):
        d = _serialize_portal_entry(e)
        d["global_index"] = i
        entries_serialized.append(d)

    return {
        "entries": entries_serialized,
        "total": len(portal.entries),
        "transfer_cap": portal.transfer_cap,
        "transfers_remaining": remaining,
        "prestige": prestige,
    }


@app.get("/sessions/{session_id}/season/portal")
def season_portal_get(session_id: str):
    session = _get_session(session_id)
    portal = session.get("quick_portal")
    if portal is None:
        raise HTTPException(status_code=400, detail="No quick portal generated. POST to /season/portal/generate first.")

    human_team = session.get("portal_human_team", "")
    remaining = portal.transfers_remaining(human_team)

    available = portal.get_available()
    avail_serialized = []
    for e in available:
        idx = portal.entries.index(e)
        d = _serialize_portal_entry(e)
        d["global_index"] = idx
        avail_serialized.append(d)

    committed = [e for e in portal.entries if e.committed_to == human_team]
    committed_serialized = []
    for e in committed:
        d = _serialize_portal_entry(e)
        committed_serialized.append(d)

    return {
        "entries": avail_serialized,
        "committed": committed_serialized,
        "total": len(portal.entries),
        "available_count": len(available),
        "transfer_cap": portal.transfer_cap,
        "transfers_remaining": remaining,
        "human_team": human_team,
    }


@app.post("/sessions/{session_id}/season/portal/commit")
def season_portal_commit(session_id: str, req: SeasonPortalCommitRequest):
    team_name = req.team_name
    entry_index = req.entry_index
    session = _get_session(session_id)
    season = _require_season(session)
    portal = session.get("quick_portal")
    if portal is None:
        raise HTTPException(status_code=400, detail="No quick portal generated. POST to /season/portal/generate first.")

    if entry_index < 0 or entry_index >= len(portal.entries):
        raise HTTPException(status_code=400, detail="Invalid entry index")

    entry = portal.entries[entry_index]
    success = portal.instant_commit(team_name, entry)
    if not success:
        remaining = portal.transfers_remaining(team_name)
        if remaining == 0:
            raise HTTPException(status_code=400, detail="Transfer cap reached — no more portal slots available.")
        raise HTTPException(status_code=400, detail="Cannot commit this player (already committed or withdrawn)")

    if team_name in season.teams:
        from engine.front_ratings import front_kwargs
        card = entry.player_card
        new_player = Player(
            number=max((p.number for p in season.teams[team_name].players), default=0) + 1,
            name=card.full_name,
            position=card.position,
            speed=card.speed,
            stamina=card.stamina,
            kicking=card.kicking,
            lateral_skill=card.lateral_skill,
            tackling=card.tackling,
            agility=card.agility,
            power=card.power,
            awareness=card.awareness,
            hands=card.hands,
            kick_power=card.kick_power,
            kick_accuracy=card.kick_accuracy,
            player_id=card.player_id,
            nationality=card.nationality,
            hometown_city=card.hometown_city,
            hometown_state=card.hometown_state,
            hometown_country=card.hometown_country,
            high_school=card.high_school,
            height=card.height,
            weight=card.weight,
            year=card.year,
            potential=card.potential,
            development=card.development,
            **front_kwargs(card),
        )
        new_player.archetype = assign_archetype(new_player)
        season.teams[team_name].players.append(new_player)

    remaining = portal.transfers_remaining(team_name)

    return {
        "committed": True,
        "player": _serialize_portal_entry(entry),
        "team": team_name,
        "transfers_remaining": remaining,
        "transfer_cap": portal.transfer_cap,
    }


@app.post("/sessions/{session_id}/season/portal/skip")
def season_portal_skip(session_id: str):
    session = _get_session(session_id)
    _require_season(session)
    session["phase"] = "regular"
    return {"phase": "regular", "skipped": True}


# ──────────────────────────────────────────────────────────────────────
# COACHING STAFF ENDPOINTS (season mode — browse & pick staff pre-game)
# ──────────────────────────────────────────────────────────────────────

def _serialize_coach_card(card) -> dict:
    """Serialize a CoachCard for API responses."""
    from engine.coaching import CoachCard, CLASSIFICATION_LABELS, HC_AFFINITY_LABELS
    if isinstance(card, dict):
        return card
    from engine.coach_career import ensure, active_management, seeks_hc, requires_calls
    career = ensure(card)
    return {
        "coach_id": card.coach_id,
        "name": card.full_name,
        "role": card.role,
        "overall": card.overall,
        "star_rating": card.star_rating,
        "classification": card.classification,
        "classification_label": card.classification_label,
        "sub_archetype": card.sub_archetype,
        "sub_archetype_label": card.sub_archetype_label,
        "hc_affinity": card.hc_affinity,
        "hc_affinity_label": card.hc_affinity_label,
        "composure_label": card.composure_label,
        "leadership": card.leadership,
        "composure": card.composure,
        "rotations": card.rotations,
        "development": card.development,
        "recruiting": card.recruiting,
        "power_play": card.power_play,
        "penalty_kill": card.penalty_kill,
        "visible_score": card.visible_score,
        "career_wins": card.career_wins,
        "career_losses": card.career_losses,
        "win_percentage": round(card.win_percentage, 3),
        "championships": card.championships,
        "seasons_coached": card.seasons_coached,
        "contract_years_remaining": card.contract_years_remaining,
        "contract_salary": card.contract_salary,
        "philosophy": card.philosophy,
        "coaching_style": card.coaching_style,
        "personality": card.personality,
        "background": card.background,
        "wants_hc": card.wants_hc,
        "seeks_hc": seeks_hc(card),
        "hc_readiness": card.hc_meter,
        "market_reputation": career["reputation"],
        "role_years": dict(career["role_years"]),
        "career_path": dict(career.get("career_path",{})),
        "former_head_coach": career["ever_head_coach"] and card.role != "head_coach",
        "requires_play_calling": requires_calls(card,card.role),
        "management_profile": active_management(card),
        "alma_mater": card.alma_mater,
    }


@app.get("/sessions/{session_id}/season/coaching-staff")
def season_coaching_staff_get(session_id: str, team: Optional[str] = Query(None)):
    """Get the current coaching staff for a team (or the human team)."""
    session = _get_session(session_id)
    season = _require_season(session)
    staffs = session.get("coaching_staffs", season.coaching_staffs)

    human_teams = session.get("human_teams", [])
    team_name = team or (human_teams[0] if human_teams else "")
    if not team_name:
        raise HTTPException(status_code=400, detail="No team specified")

    staff = staffs.get(team_name, {})
    serialized = {}
    for role, card in staff.items():
        serialized[role] = _serialize_coach_card(card)

    from engine.coaching import compute_dev_aura
    from engine.coach_career import caller
    aura = compute_dev_aura(staff)
    from engine.position_staff import coverage
    from engine.coach_roles import POSITION_ROLES

    return {
        "team": team_name,
        "staff": serialized,
        "position_assignments": coverage(staff),
        "position_payroll": sum(c.contract_salary for r,c in staff.items() if r in POSITION_ROLES),
        "play_callers": {role: selected.coach_id for role in ("oc","dc","stc")
                         if (selected := caller(staff,role)) is not None},
        "dev_aura": round(aura, 4),
        "dev_aura_max_boost_pct": round(aura * 100, 1),
    }


@app.post("/sessions/{session_id}/season/coaching-staff/generate-pool")
def season_coaching_pool_generate(session_id: str):
    """Generate a pool of available coaches the human can pick from."""
    from engine.transfer_portal import estimate_prestige_from_roster
    session = _get_session(session_id)
    season = _require_season(session)

    from engine.coaching import generate_coach_card
    from engine.coach_roles import ALL_ROLES, POSITION_ROLES

    human_teams = session.get("human_teams", [])
    human_team = human_teams[0] if human_teams else ""
    prestige = 50
    if human_team and human_team in season.teams:
        prestige = estimate_prestige_from_roster(season.teams[human_team].players)

    rng = random.Random()
    pool = []
    # Generate 5 candidates per role (HC, OC, DC, STC) = 20 total
    for role in ALL_ROLES:
        for _ in range(3 if role in POSITION_ROLES else 5):
            card = generate_coach_card(
                role=role, team_name="", prestige=rng.randint(max(20, prestige - 20), min(95, prestige + 15)),
                year=2026, rng=rng,
            )
            pool.append(card)

    session["coaching_pool"] = pool
    serialized = [_serialize_coach_card(c) for c in pool]

    return {
        "pool": serialized,
        "total": len(pool),
        "team_prestige": prestige,
    }


class CoachHireRequest(BaseModel):
    coach_id: str
    role: str  # role to hire them into


@app.post("/sessions/{session_id}/season/coaching-staff/hire")
def season_coaching_hire(session_id: str, req: CoachHireRequest):
    """Hire a coach from the pool into a specific role on the human team."""
    session = _get_session(session_id)
    season = _require_season(session)

    pool = session.get("coaching_pool", [])
    if not pool:
        raise HTTPException(status_code=400, detail="No coaching pool generated. POST to /season/coaching-staff/generate-pool first.")

    human_teams = session.get("human_teams", [])
    human_team = human_teams[0] if human_teams else ""
    if not human_team:
        raise HTTPException(status_code=400, detail="No human team")

    # Find the coach in the pool
    target = None
    for card in pool:
        if card.coach_id == req.coach_id:
            target = card
            break

    if target is None:
        raise HTTPException(status_code=404, detail="Coach not found in pool")

    from engine.coach_roles import ALL_ROLES, POSITION_ROLES
    from engine.coaching import get_acceptable_roles
    if req.role not in ALL_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role: {req.role}")

    if req.role in POSITION_ROLES or target.role in POSITION_ROLES:
        if req.role not in get_acceptable_roles(target):
            raise HTTPException(status_code=400,detail="Coach is not qualified for that assignment.")
    # Set the coach on the team
    from engine.coach_career import appoint, requires_calls, active_management
    staffs = session.get("coaching_staffs", season.coaching_staffs)
    hc = staffs.get(human_team,{}).get("head_coach")
    if requires_calls(target,req.role) and active_management(hc).get("retained_call") == req.role:
        raise HTTPException(status_code=400,detail="This former head coach requires play-calling authority.")
    if req.role in POSITION_ROLES:
        from engine.position_staff import desired_positions, position_salary
        from engine.transfer_portal import estimate_prestige_from_roster
        dynasty = session.get("dynasty")
        prestige = (dynasty.team_prestige.get(human_team,50) if dynasty else
                    estimate_prestige_from_roster(season.teams[human_team].players))
        if req.role not in staffs.get(human_team,{}) and req.role not in desired_positions(prestige):
            raise HTTPException(status_code=400,detail="This program has not funded that dedicated assignment.")
        target.contract_salary = position_salary(target,prestige,random.Random(),req.role)
        target.contract_years_remaining = 2
        target.contract_buyout = target.contract_salary
        target.year_signed = getattr(dynasty,"current_year",2026)
    target.team_name = human_team
    appoint(target,req.role)
    if human_team not in staffs:
        staffs[human_team] = {}
    old_coach = staffs[human_team].get(req.role)
    staffs[human_team][req.role] = target
    season.coaching_staffs = staffs
    if session.get("dynasty") is not None:
        session["dynasty"]._coaching_staffs[human_team] = staffs[human_team]

    # Remove from pool
    pool.remove(target)

    from engine.coaching import compute_dev_aura
    aura = compute_dev_aura(staffs[human_team])

    return {
        "hired": True,
        "coach": _serialize_coach_card(target),
        "role": req.role,
        "replaced": _serialize_coach_card(old_coach) if old_coach else None,
        "dev_aura": round(aura, 4),
    }


@app.get("/sessions/{session_id}/rivalries")
def get_rivalries(session_id: str):
    session = _get_session(session_id)
    season = session.get("season")
    dynasty = session.get("dynasty")
    if dynasty:
        return {"rivalries": dynasty.rivalries}
    elif season:
        return {"rivalries": season.rivalries}
    return {"rivalries": {}}


@app.post("/sessions/{session_id}/rivalries")
def set_rivalries(session_id: str, req: SetRivalriesRequest):
    session = _get_session(session_id)
    dynasty = session.get("dynasty")
    season = session.get("season")

    if dynasty:
        if req.team not in dynasty.rivalries:
            dynasty.rivalries[req.team] = {"conference": [], "non_conference": []}
        entry = dynasty.rivalries[req.team]
        for key in ("conference", "non_conference"):
            if isinstance(entry.get(key), str) or entry.get(key) is None:
                entry[key] = [entry[key]] if isinstance(entry.get(key), str) and entry[key] else []
        if req.conference_rival is not None:
            entry["conference"] = [req.conference_rival] if req.conference_rival else []
        if req.non_conference_rival is not None:
            entry["non_conference"] = [req.non_conference_rival] if req.non_conference_rival else []

    if season:
        if req.team not in season.rivalries:
            season.rivalries[req.team] = {"conference": [], "non_conference": []}
        entry = season.rivalries[req.team]
        for key in ("conference", "non_conference"):
            if isinstance(entry.get(key), str) or entry.get(key) is None:
                entry[key] = [entry[key]] if isinstance(entry.get(key), str) and entry[key] else []
        if req.conference_rival is not None:
            entry["conference"] = [req.conference_rival] if req.conference_rival else []
        if req.non_conference_rival is not None:
            entry["non_conference"] = [req.non_conference_rival] if req.non_conference_rival else []

    updated = {}
    if dynasty:
        updated = dynasty.rivalries.get(req.team, {})
    elif season:
        updated = season.rivalries.get(req.team, {})

    return {"team": req.team, "rivalries": updated}


@app.get("/sessions/{session_id}/rivalry-history")
def get_rivalry_history(session_id: str):
    session = _get_session(session_id)
    dynasty = session.get("dynasty")
    if not dynasty:
        raise HTTPException(status_code=400, detail="Rivalry history only available in dynasty mode")
    return {"rivalry_ledger": dynasty.rivalry_ledger}


@app.get("/sessions/{session_id}/rivalry-history/{team}")
def get_team_rivalry_history(session_id: str, team: str):
    session = _get_session(session_id)
    dynasty = session.get("dynasty")
    if not dynasty:
        raise HTTPException(status_code=400, detail="Rivalry history only available in dynasty mode")
    team_rivalries = {}
    for key, entry in dynasty.rivalry_ledger.items():
        if team in key.split("|"):
            team_rivalries[key] = entry
    return {"team": team, "rivalry_history": team_rivalries}


# ═══════════════════════════════════════════════════════════════════════
# DRAFTYQUEENZ ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════

class DQPickRequest(BaseModel):
    pick_type: str
    game_idx: int
    selection: str
    amount: int

class DQParlayLeg(BaseModel):
    pick_type: str
    game_idx: int
    selection: str

class DQParlayRequest(BaseModel):
    legs: List[DQParlayLeg]
    amount: int

class DQRosterSlotRequest(BaseModel):
    slot: str
    player_tag: str
    team_name: str

class DQDonateRequest(BaseModel):
    donation_type: str
    amount: int
    target_team: str = ""


def _require_dq(session: dict) -> "DraftyQueenzManager":
    from engine.draftyqueenz import DraftyQueenzManager
    mgr = session.get("dq_manager")
    if mgr is None:
        raise HTTPException(status_code=400, detail="DraftyQueenz not active for this session")
    return mgr


def _get_prestige_map(session: dict) -> Dict[str, int]:
    dynasty = session.get("dynasty")
    if dynasty and dynasty.team_prestige:
        return dict(dynasty.team_prestige)
    season = session.get("season")
    if season:
        from engine.season import estimate_team_prestige_from_roster
        return {
            name: estimate_team_prestige_from_roster(t)
            for name, t in season.teams.items()
        }
    return {}


@app.get("/sessions/{session_id}/dq/status")
def dq_status(session_id: str):
    session = _get_session(session_id)
    mgr = _require_dq(session)
    return {
        "bankroll": mgr.bankroll.balance,
        "peak_bankroll": mgr.peak_bankroll,
        "season_year": mgr.season_year,
        "total_earned": mgr.total_earned,
        "total_wagered": mgr.total_wagered,
        "total_donated": mgr.total_donated,
        "career_donated": mgr.career_donated,
        "pick_accuracy": mgr.pick_accuracy,
        "fantasy_top3_rate": mgr.fantasy_top3_rate,
        "roi": mgr.roi,
        "booster_tier": mgr.booster_tier[0],
        "booster_tier_desc": mgr.booster_tier[1],
        "next_tier": {"amount_needed": mgr.next_tier[0], "name": mgr.next_tier[1]} if mgr.next_tier else None,
        "active_boosts": mgr.get_active_boosts(),
        "recent_transactions": mgr.bankroll.history[-10:],
    }


@app.post("/sessions/{session_id}/dq/start-week/{week}")
def dq_start_week(session_id: str, week: int):
    session = _get_session(session_id)
    mgr = _require_dq(session)
    season = _require_season(session)

    if week in mgr.weekly_contests:
        contest = mgr.weekly_contests[week]
        odds_resp = dq_get_odds(session_id, week)
        return {
            "week": week,
            "odds": odds_resp.get("odds", [o.to_dict() for o in contest.odds]),
            "pool_size": len(contest.player_pool),
            "already_started": True,
        }

    from engine.pro_league import ProLeagueSeason
    from types import SimpleNamespace
    if isinstance(season, ProLeagueSeason):
        # ProLeagueSeason.schedule is List[List[Matchup]]; weeks are 1-indexed.
        # Completion is tracked via season.current_week, not a per-game flag.
        week_idx = week - 1
        if week <= season.current_week or week_idx < 0 or week_idx >= len(season.schedule):
            week_games = []
        else:
            week_games = [
                SimpleNamespace(
                    home_team=season.teams[m.home_key].name if m.home_key in season.teams else m.home_key,
                    away_team=season.teams[m.away_key].name if m.away_key in season.teams else m.away_key,
                    week=m.week,
                    matchup_key=m.matchup_key,
                    home_key=m.home_key,
                    away_key=m.away_key,
                )
                for m in season.schedule[week_idx]
            ]
    else:
        week_games = [g for g in season.schedule if g.week == week and not g.completed]
    if not week_games:
        raise HTTPException(status_code=400, detail=f"No unplayed games for week {week}")

    prestige_map = _get_prestige_map(session)
    standings_map = {r.team_name: r for r in season.get_standings_sorted()} if season.standings else None

    contest = mgr.start_week(week, week_games, season.teams, prestige_map, standings_map)

    odds_resp = dq_get_odds(session_id, week)
    return {
        "week": week,
        "odds": odds_resp.get("odds", [o.to_dict() for o in contest.odds]),
        "pool_size": len(contest.player_pool),
        "bankroll": mgr.bankroll.balance,
        "already_started": False,
    }


@app.get("/sessions/{session_id}/dq/contest/{week}")
def dq_get_contest(session_id: str, week: int):
    session = _get_session(session_id)
    mgr = _require_dq(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=404, detail=f"No contest for week {week}")
    return contest.to_dict()


@app.get("/sessions/{session_id}/dq/odds/{week}")
def dq_get_odds(session_id: str, week: int):
    from engine.draftyqueenz import format_moneyline
    session = _get_session(session_id)
    mgr = _require_dq(session)
    season = _require_season(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=404, detail=f"No contest for week {week}")

    prestige_map = _get_prestige_map(session)
    standings_map = {r.team_name: r for r in season.get_standings_sorted()} if season.standings else {}

    try:
        power_ranked = season.get_all_power_rankings() if season.standings else []
        rank_map: dict[str, int] = {name: idx for idx, (name, _pi, _qw) in enumerate(power_ranked, 1)}
    except Exception:
        rank_map = {}

    def _team_context(team_name: str) -> dict:
        """Build context dict for a team: record, prestige, star player, rank."""
        ctx: dict = {"name": team_name}
        rec = standings_map.get(team_name)
        if rec:
            ctx["record"] = rec.record_str
            ctx["wins"] = rec.wins
            ctx["losses"] = rec.losses
            ctx["ties"] = getattr(rec, "ties", 0)
            ctx["conf"] = getattr(rec, "conference", "") or ""
            ctx["conf_record"] = rec.conf_record_str
            ctx["avg_opi"] = round(getattr(rec, "avg_opi", 0), 1)
        else:
            ctx["record"] = "0-0"
            ctx["wins"] = 0
            ctx["losses"] = 0
            ctx["conf"] = ""
            ctx["conf_record"] = ""
            ctx["avg_opi"] = 0
        rk = rank_map.get(team_name, 0)
        ctx["rank"] = rk if rk <= 25 else 0
        ctx["prestige"] = prestige_map.get(team_name, 50)
        team_obj = season.teams.get(team_name)
        if team_obj and team_obj.players:
            best = max(team_obj.players, key=lambda p: getattr(p, "overall", 0))
            ctx["star"] = getattr(best, "name", "")
            ctx["star_pos"] = getattr(best, "position", "")
            ctx["star_ovr"] = getattr(best, "overall", 0)
        return ctx

    odds_list = []
    for i, o in enumerate(contest.odds):
        d = o.to_dict()
        d["game_idx"] = i
        d["home_ml_display"] = format_moneyline(o.home_moneyline)
        d["away_ml_display"] = format_moneyline(o.away_moneyline)
        d["home_ctx"] = _team_context(o.home_team)
        d["away_ctx"] = _team_context(o.away_team)
        odds_list.append(d)
    return {"week": week, "odds": odds_list}


@app.post("/sessions/{session_id}/dq/pick/{week}")
def dq_place_pick(session_id: str, week: int, req: DQPickRequest):
    session = _get_session(session_id)
    mgr = _require_dq(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=400, detail=f"No contest for week {week}. Start the week first.")
    if contest.resolved:
        raise HTTPException(status_code=400, detail="This week's contest is already resolved.")

    pick, err = contest.make_pick(mgr.bankroll, req.pick_type, req.game_idx, req.selection, req.amount)
    if err:
        raise HTTPException(status_code=400, detail=err)
    return {
        "pick": pick.to_dict(),
        "bankroll": mgr.bankroll.balance,
        "total_picks": len(contest.picks),
    }


@app.post("/sessions/{session_id}/dq/parlay/{week}")
def dq_place_parlay(session_id: str, week: int, req: DQParlayRequest):
    session = _get_session(session_id)
    mgr = _require_dq(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=400, detail=f"No contest for week {week}.")
    if contest.resolved:
        raise HTTPException(status_code=400, detail="This week's contest is already resolved.")

    legs = [(l.pick_type, l.game_idx, l.selection) for l in req.legs]
    parlay, err = contest.make_parlay(mgr.bankroll, legs, req.amount)
    if err:
        raise HTTPException(status_code=400, detail=err)
    return {
        "parlay": parlay.to_dict(),
        "bankroll": mgr.bankroll.balance,
        "total_parlays": len(contest.parlays),
    }


@app.post("/sessions/{session_id}/dq/fantasy/enter/{week}")
def dq_enter_fantasy(session_id: str, week: int):
    from engine.draftyqueenz import FANTASY_ENTRY_FEE
    session = _get_session(session_id)
    mgr = _require_dq(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=400, detail=f"No contest for week {week}.")

    ok, err = mgr.enter_fantasy(week)
    if not ok:
        raise HTTPException(status_code=400, detail=err)
    return {
        "entered": True,
        "bankroll": mgr.bankroll.balance,
        "entry_fee": FANTASY_ENTRY_FEE,
    }


@app.get("/sessions/{session_id}/dq/fantasy/pool/{week}")
def dq_fantasy_pool(session_id: str, week: int, position: Optional[str] = None):
    from engine.draftyqueenz import POSITION_NAMES, SALARY_CAP
    session = _get_session(session_id)
    mgr = _require_dq(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=404, detail=f"No contest for week {week}")

    pool = contest.player_pool
    if position:
        pool = [fp for fp in pool if fp.position_tag == position.upper()]

    # Add depth rank label for display context
    pool_data = []
    for fp in pool:
        depth_label = ""
        tag_num = "".join(c for c in fp.tag if c.isdigit())
        if tag_num:
            rank = int(tag_num)
            depth_label = ["Starter", "Backup", "3rd string"][min(rank - 1, 2)] if rank <= 3 else "Reserve"
        pool_data.append({
            "tag": fp.tag,
            "name": fp.name,
            "team": fp.team_name,
            "position": fp.position_tag,
            "position_name": POSITION_NAMES.get(fp.position_tag, fp.position_tag),
            "overall": fp.overall,
            "salary": fp.salary,
            "projected": round(fp.projected_pts, 1),
            "depth": depth_label,
        })

    return {
        "week": week,
        "pool": pool_data,
        "salary_cap": SALARY_CAP,
    }


@app.post("/sessions/{session_id}/dq/fantasy/set-slot/{week}")
def dq_set_roster_slot(session_id: str, week: int, req: DQRosterSlotRequest):
    from engine.draftyqueenz import SALARY_CAP
    session = _get_session(session_id)
    mgr = _require_dq(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=400, detail=f"No contest for week {week}")
    if contest.user_roster is None:
        raise HTTPException(status_code=400, detail="Enter fantasy first before setting roster slots.")

    player = None
    for fp in contest.player_pool:
        if fp.tag == req.player_tag and fp.team_name == req.team_name:
            player = fp
            break
    if player is None:
        raise HTTPException(status_code=404, detail=f"Player {req.player_tag} ({req.team_name}) not found in pool.")

    err = contest.user_roster.set_slot(req.slot, player)
    if err:
        raise HTTPException(status_code=400, detail=err)

    return {
        "roster": contest.user_roster.to_dict(),
        "salary_remaining": SALARY_CAP - contest.user_roster.total_salary,
    }


@app.delete("/sessions/{session_id}/dq/fantasy/clear-slot/{week}/{slot}")
def dq_clear_roster_slot(session_id: str, week: int, slot: str):
    from engine.draftyqueenz import SALARY_CAP
    session = _get_session(session_id)
    mgr = _require_dq(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=400, detail=f"No contest for week {week}")
    if contest.user_roster is None:
        raise HTTPException(status_code=400, detail="No fantasy roster to clear.")
    contest.user_roster.clear_slot(slot)
    return {"roster": contest.user_roster.to_dict(), "salary_remaining": SALARY_CAP - contest.user_roster.total_salary}


@app.get("/sessions/{session_id}/dq/fantasy/roster/{week}")
def dq_get_roster(session_id: str, week: int):
    from engine.draftyqueenz import SALARY_CAP
    session = _get_session(session_id)
    mgr = _require_dq(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=404, detail=f"No contest for week {week}")
    if contest.user_roster is None:
        return {"entered": False, "roster": None}
    return {
        "entered": True,
        "roster": contest.user_roster.to_dict(),
        "salary_remaining": SALARY_CAP - contest.user_roster.total_salary,
    }


@app.post("/sessions/{session_id}/dq/resolve/{week}")
def dq_resolve_week(session_id: str, week: int):
    session = _get_session(session_id)
    mgr = _require_dq(session)
    season = _require_season(session)
    contest = mgr.weekly_contests.get(week)
    if contest is None:
        raise HTTPException(status_code=400, detail=f"No contest for week {week}")
    if contest.resolved:
        return {
            "already_resolved": True,
            "prediction_earnings": contest.prediction_earnings,
            "fantasy_earnings": contest.fantasy_earnings,
            "jackpot_bonus": contest.jackpot_bonus,
            "bankroll": mgr.bankroll.balance,
        }

    week_games = [g for g in season.schedule if g.week == week and g.completed]
    if not week_games:
        raise HTTPException(status_code=400, detail=f"Week {week} games haven't been simulated yet.")

    game_results = {}
    for g in week_games:
        if g.full_result:
            key = f"{g.home_team} vs {g.away_team}"
            game_results[key] = g.full_result

    mgr.resolve_week(week, game_results)

    result = {
        "resolved": True,
        "prediction_earnings": contest.prediction_earnings,
        "fantasy_earnings": contest.fantasy_earnings,
        "jackpot_bonus": contest.jackpot_bonus,
        "bankroll": mgr.bankroll.balance,
        "picks": [p.to_dict() for p in contest.picks],
        "parlays": [p.to_dict() for p in contest.parlays],
    }

    if contest.user_roster:
        ai_scores = sorted([r.total_points for r in contest.ai_rosters], reverse=True)
        user_pts = contest.user_roster.total_points
        rank = sum(1 for s in ai_scores if s > user_pts) + 1
        result["fantasy_rank"] = rank
        result["fantasy_points"] = user_pts
        result["user_roster"] = contest.user_roster.to_dict()

    return result


@app.post("/sessions/{session_id}/dq/donate")
def dq_donate(session_id: str, req: DQDonateRequest):
    session = _get_session(session_id)
    mgr = _require_dq(session)
    donation, err = mgr.donate(req.donation_type, req.amount, target_team=req.target_team)
    if err:
        raise HTTPException(status_code=400, detail=err)
    return {
        "donation": donation.to_dict(),
        "bankroll": mgr.bankroll.balance,
        "career_donated": mgr.career_donated,
        "booster_tier": mgr.booster_tier[0],
        "active_boosts": mgr.get_active_boosts(),
        "team_boosts": mgr.get_all_team_boosts(),
    }


@app.get("/sessions/{session_id}/dq/portfolio")
def dq_portfolio(session_id: str):
    from engine.draftyqueenz import DONATION_TYPES
    session = _get_session(session_id)
    mgr = _require_dq(session)
    tier_name, tier_desc = mgr.booster_tier
    next_info = mgr.next_tier
    boosts = mgr.get_active_boosts()

    boost_details = []
    for dtype, info in DONATION_TYPES.items():
        val = boosts.get(dtype, 0)
        pct = min(100, val / info["cap"] * 100) if info["cap"] > 0 else 0
        boost_details.append({
            "type": dtype,
            "label": info["label"],
            "description": info["description"],
            "current_value": round(val, 2),
            "cap": info["cap"],
            "progress_pct": round(pct, 1),
        })

    human_teams = session.get("human_teams", [])

    team_boost_details = {}
    all_team_boosts = mgr.get_all_team_boosts()
    for team_name in (list(all_team_boosts.keys()) + human_teams):
        if team_name in team_boost_details:
            continue
        team_boosts = mgr.get_active_boosts(team_name=team_name)
        details = []
        for dtype, info in DONATION_TYPES.items():
            val = team_boosts.get(dtype, 0)
            pct = min(100, val / info["cap"] * 100) if info["cap"] > 0 else 0
            details.append({
                "type": dtype,
                "label": info["label"],
                "description": info["description"],
                "current_value": round(val, 2),
                "cap": info["cap"],
                "progress_pct": round(pct, 1),
            })
        team_boost_details[team_name] = details

    return {
        "booster_tier": tier_name,
        "booster_tier_desc": tier_desc,
        "career_donated": mgr.career_donated,
        "next_tier": {"amount_needed": next_info[0], "name": next_info[1]} if next_info else None,
        "boosts": boost_details,
        "team_boosts": team_boost_details,
        "human_teams": human_teams,
        "donations": [d.to_dict() for d in mgr.donations],
        "donation_types": {
            k: {"label": v["label"], "description": v["description"], "per_10k": v["per_10k"], "cap": v["cap"]}
            for k, v in DONATION_TYPES.items()
        },
    }


@app.get("/sessions/{session_id}/dq/history")
def dq_history(session_id: str):
    """Return all picks across all weeks with running P&L totals."""
    session = _get_session(session_id)
    mgr = _require_dq(session)
    all_picks = []
    total_won = 0
    total_lost = 0
    total_pending = 0
    for week_num in sorted(mgr.weekly_contests.keys()):
        contest = mgr.weekly_contests[week_num]
        for pick in contest.picks:
            d = pick.to_dict()
            d["week"] = week_num
            d["resolved"] = contest.resolved
            all_picks.append(d)
            if pick.result == "win":
                total_won += pick.payout
            elif pick.result == "loss":
                total_lost += pick.amount
            elif not contest.resolved:
                total_pending += pick.amount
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
            elif not contest.resolved:
                total_pending += parlay.amount
    return {
        "picks": all_picks,
        "total_won": total_won,
        "total_lost": total_lost,
        "net": total_won - total_lost,
        "total_pending": total_pending,
    }


@app.get("/sessions/{session_id}/dq/summary")
def dq_summary(session_id: str):
    session = _get_session(session_id)
    mgr = _require_dq(session)
    return mgr.season_summary()


# ---------------------------------------------------------------------------
# DraftyQueenz Standalone Mode
# ---------------------------------------------------------------------------

class DQCreateRequest(BaseModel):
    name: str = "DQ Fantasy Season"
    ai_seed: int = 0
    num_conferences: int = 16
    games_per_team: int = 12
    playoff_size: int = 8
    bowl_count: int = 4


@app.post("/sessions/{session_id}/dq/create-season")
def dq_create_season(session_id: str, req: DQCreateRequest):
    """Create a season specifically for DQ standalone mode (no human teams)."""
    from engine.geography import get_geographic_conference_defaults
    from engine.injuries import InjuryTracker
    from engine.draftyqueenz import DraftyQueenzManager
    session = _get_session(session_id)

    teams, team_states = load_teams_with_states(TEAMS_DIR, fresh=True)
    team_names = list(teams.keys())

    conferences = get_geographic_conference_defaults(TEAMS_DIR, team_names, req.num_conferences)

    ai_configs = auto_assign_all_teams(
        TEAMS_DIR, human_teams=[], human_configs={},
        seed=req.ai_seed if req.ai_seed else None,
    )
    style_configs = {}
    for tname in teams:
        style_configs[tname] = ai_configs.get(
            tname, {"offense_style": "balanced", "defense_style": "swarm", "st_scheme": "aces"}
        )

    rivalries_dict = auto_assign_rivalries(
        conferences=conferences, team_states=team_states,
        human_team=None, existing_rivalries=None,
    )

    coaching_staffs = load_coaching_staffs_from_directory(TEAMS_DIR)

    season = create_season(
        req.name, teams, style_configs,
        conferences=conferences, games_per_team=req.games_per_team,
        team_states=team_states, rivalries=rivalries_dict,
        coaching_staffs=coaching_staffs,
    )

    session["season"] = season
    session["human_teams"] = []
    season.human_teams = []
    session["phase"] = "regular"
    session["config"] = {
        "playoff_size": req.playoff_size,
        "bowl_count": req.bowl_count,
        "games_per_team": req.games_per_team,
    }
    session["injury_tracker"] = InjuryTracker()
    session["injury_tracker"].seed(req.ai_seed if req.ai_seed else 42)
    season.injury_tracker = session["injury_tracker"]
    session["dq_manager"] = DraftyQueenzManager(
        manager_name="Fantasy GM", season_year=2026,
    )
    session["history"] = []
    session["coaching_staffs"] = season.coaching_staffs

    return {
        "status": _serialize_season_status(session),
        "dq": {
            "bankroll": session["dq_manager"].bankroll.balance,
            "booster_tier": session["dq_manager"].booster_tier[0],
        },
        "total_weeks": season.get_total_weeks(),
    }


class DQAdvanceWeekRequest(BaseModel):
    pass


@app.post("/sessions/{session_id}/dq/advance-week")
def dq_advance_week(session_id: str, req: DQAdvanceWeekRequest = DQAdvanceWeekRequest()):
    """Simulate the next week and return DQ-relevant results."""
    session = _get_session(session_id)
    season = _require_season(session)
    mgr = _require_dq(session)

    if session["phase"] != "regular":
        raise HTTPException(status_code=400, detail=f"Season not in regular phase: {session['phase']}")

    next_week = season.get_next_unplayed_week()
    if next_week is None:
        raise HTTPException(status_code=400, detail="Regular season is complete")

    # DQ decoupled from the sim — no team boosts.
    games = season.simulate_week(week=next_week, dq_team_boosts=None)

    if season.is_regular_season_complete():
        session["phase"] = "playoffs_pending"

    return {
        "week": next_week,
        "games_count": len(games),
        "season_complete": season.is_regular_season_complete(),
        "phase": session["phase"],
        "status": _serialize_season_status(session),
        "engine": "full",
    }


def _get_league_config(league: str) -> "ProLeagueConfig":
    from engine.pro_league import ProLeagueConfig
    config = _get_league_configs().get(league.lower())
    if not config:
        raise HTTPException(status_code=404, detail=f"League '{league}' not found. Available: {list(_get_league_configs().keys())}")
    return config


def _get_pro_session(league: str, session_id: str) -> "ProLeagueSeason":
    from engine.db import load_pro_league as db_load_pro_league
    from engine.pro_league import ProLeagueSeason
    key = f"{league.lower()}_{session_id}"
    if key not in pro_sessions:
        # Try restoring from database
        season, _ = db_load_pro_league(league.lower(), session_id)
        if season is not None:
            pro_sessions[key] = season
        else:
            raise HTTPException(status_code=404, detail=f"Pro league session '{key}' not found")
    _pro_session_accessed[key] = time.time()
    return pro_sessions[key]


def _auto_save_pro(league: str, session_id: str):
    """Save pro league state to database after mutations."""
    from engine.db import save_pro_league as db_save_pro_league
    from engine.draftyqueenz import DraftyQueenzManager
    key = f"{league.lower()}_{session_id}"
    season = pro_sessions.get(key)
    if season:
        dq = DraftyQueenzManager(manager_name=f"{season.config.league_name} Bettor")
        try:
            db_save_pro_league(league.lower(), session_id, season, dq)
        except Exception:
            pass  # non-critical, log in production


@app.post("/api/pro/{league}/new")
def pro_league_new(league: str):
    from engine.pro_league import ProLeagueSeason
    config = _get_league_config(league)
    session_id = str(uuid.uuid4())[:8]
    key = f"{league.lower()}_{session_id}"
    season = ProLeagueSeason(config)
    pro_sessions[key] = season
    _auto_save_pro(league, session_id)
    return {
        "league": league.lower(),
        "session_id": session_id,
        "key": key,
        "status": season.get_status(),
    }


@app.get("/api/pro/{league}/{session_id}/standings")
def pro_league_standings(league: str, session_id: str):
    season = _get_pro_session(league, session_id)
    return season.get_standings()


@app.get("/api/pro/{league}/{session_id}/schedule")
def pro_league_schedule(league: str, session_id: str):
    season = _get_pro_session(league, session_id)
    return season.get_schedule()


@app.post("/api/pro/{league}/{session_id}/sim-week")
async def pro_league_sim_week(league: str, session_id: str):
    season = _get_pro_session(league, session_id)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(_sim_executor, season.sim_week)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    _auto_save_pro(league, session_id)
    return result


@app.post("/api/pro/{league}/{session_id}/sim-all")
async def pro_league_sim_all(league: str, session_id: str):
    season = _get_pro_session(league, session_id)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(_sim_executor, season.sim_all)
    _auto_save_pro(league, session_id)
    return result


@app.get("/api/pro/{league}/{session_id}/game/{week}/{matchup}")
def pro_league_box_score(league: str, session_id: str, week: int, matchup: str):
    season = _get_pro_session(league, session_id)
    box = season.get_box_score(week, matchup)
    if not box:
        raise HTTPException(status_code=404, detail=f"Game not found: week {week}, matchup '{matchup}'")
    return box


@app.post("/api/pro/{league}/{session_id}/playoffs")
async def pro_league_playoffs(league: str, session_id: str):
    season = _get_pro_session(league, session_id)
    loop = asyncio.get_event_loop()
    if season.phase == "regular_season":
        result = await loop.run_in_executor(_sim_executor, season.start_playoffs)
    else:
        result = await loop.run_in_executor(_sim_executor, season.advance_playoffs)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    _auto_save_pro(league, session_id)
    return result


@app.get("/api/pro/{league}/{session_id}/playoffs/bracket")
def pro_league_playoff_bracket(league: str, session_id: str):
    season = _get_pro_session(league, session_id)
    return season.get_playoff_bracket()


@app.get("/api/pro/{league}/{session_id}/stats")
def pro_league_stats(league: str, session_id: str, category: str = "all"):
    season = _get_pro_session(league, session_id)
    return season.get_stat_leaders(category)


@app.get("/api/pro/{league}/{session_id}/team/{team_key}")
def pro_league_team_detail(league: str, session_id: str, team_key: str):
    season = _get_pro_session(league, session_id)
    detail = season.get_team_detail(team_key)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Team '{team_key}' not found")
    return detail


@app.get("/api/pro/active")
def pro_league_active():
    active = []
    for key, season in pro_sessions.items():
        active.append({
            "key": key,
            "league": season.config.league_id,
            "league_name": season.config.league_name,
            "status": season.get_status(),
        })
    return {"active_sessions": active, "count": len(active)}


@app.get("/api/pro/{league}/{session_id}/status")
def pro_league_status(league: str, session_id: str):
    season = _get_pro_session(league, session_id)
    return season.get_status()


# ═══════════════════════════════════════════════════════════════
# FIV — INTERNATIONAL VIPERBALL
# ═══════════════════════════════════════════════════════════════

from engine.fiv import (
    create_fiv_cycle, run_continental_phase, run_playoff_phase,
    run_world_cup_phase, run_full_cycle,
    save_fiv_cycle, save_fiv_rankings, load_fiv_rankings,
    load_fiv_cycle, list_fiv_cycles, find_match_in_cycle,
    FIVRankings,
)

# In-memory active FIV cycle
_fiv_active_cycle = None
_fiv_active_cycle_data = None


class FIVCycleRequest(BaseModel):
    host_nation: Optional[str] = None
    seed: Optional[int] = None
    cvl_session_id: Optional[str] = None


@app.post("/api/fiv/cycle/new")
def fiv_new_cycle(req: FIVCycleRequest):
    """Start a new FIV cycle (optionally linked to a CVL season)."""
    global _fiv_active_cycle, _fiv_active_cycle_data

    # Load existing rankings if available
    existing_rankings = load_fiv_rankings()

    # Determine cycle number
    existing_cycles = list_fiv_cycles()
    cycle_number = len(existing_cycles) + 1

    # Pull CVL players from a completed college season if one exists
    cvl_players = None
    if req.cvl_session_id and req.cvl_session_id in sessions:
        session = sessions[req.cvl_session_id]
        season = session.get("season")
        if season and hasattr(season, "teams"):
            cvl_players = []
            for team_name, team in season.teams.items():
                for p in team.players:
                    # Tag each player with their college team for cvl_source
                    p._team_name = team_name
                    cvl_players.append(p)
    else:
        # Auto-detect: scan all sessions for a completed college season
        for sid, session in sessions.items():
            season = session.get("season")
            if season and hasattr(season, "teams") and hasattr(season, "champion"):
                cvl_players = []
                for team_name, team in season.teams.items():
                    for p in team.players:
                        p._team_name = team_name
                        cvl_players.append(p)
                if cvl_players:
                    break

    cycle = create_fiv_cycle(
        cycle_number=cycle_number,
        host_nation=req.host_nation,
        cvl_players=cvl_players,
        existing_rankings=existing_rankings,
        seed=req.seed,
    )

    # Link cycle to CVL session for auto-sync on completion
    if req.cvl_session_id:
        cycle.cvl_season_id = req.cvl_session_id

    _fiv_active_cycle = cycle
    # Persist initial rankings so Rankings tab works immediately
    if cycle.rankings:
        save_fiv_rankings(cycle.rankings)
    save_fiv_cycle(cycle)
    _fiv_active_cycle_data = cycle.to_dict()

    return {
        "cycle_number": cycle.cycle_number,
        "host_nation": cycle.host_nation,
        "phase": cycle.phase,
        "team_count": len(cycle.national_teams),
        "confederations": list(cycle.confederations_data.keys()),
        "cvl_linked": cvl_players is not None,
        "cvl_player_count": len(cvl_players) if cvl_players else 0,
    }


@app.get("/api/fiv/cycle/active")
def fiv_active_cycle():
    """Get the current active FIV cycle state."""
    global _fiv_active_cycle_data
    if _fiv_active_cycle_data:
        return _fiv_active_cycle_data

    data = load_fiv_cycle()
    if data is None:
        raise HTTPException(status_code=404, detail="No active FIV cycle")
    _fiv_active_cycle_data = data
    return data


@app.get("/api/fiv/rankings")
def fiv_rankings():
    """Get current FIV World Rankings."""
    rankings = load_fiv_rankings()
    if rankings is None:
        raise HTTPException(status_code=404, detail="No rankings available")
    ranked = rankings.get_ranked_list()
    return {
        "rankings": [{"rank": r, "code": c, "rating": round(rt, 1)} for r, c, rt in ranked],
        "total": len(ranked),
    }


@app.post("/api/fiv/continental/{conf}/sim-all")
async def fiv_sim_continental(conf: str):
    """Sim remaining games in a continental championship."""
    global _fiv_active_cycle, _fiv_active_cycle_data

    if _fiv_active_cycle is None:
        data = load_fiv_cycle()
        if data is None:
            raise HTTPException(status_code=404, detail="No active FIV cycle")
        raise HTTPException(status_code=400, detail="Cycle must be loaded in memory. Start a new cycle first.")

    if conf not in _fiv_active_cycle.confederations_data:
        raise HTTPException(status_code=404, detail=f"Confederation '{conf}' not found")

    from engine.fiv import run_continental_championship
    cc = _fiv_active_cycle.confederations_data[conf]

    loop = asyncio.get_event_loop()
    await loop.run_in_executor(
        _sim_executor,
        lambda: run_continental_championship(cc, _fiv_active_cycle.national_teams, _fiv_active_cycle.rankings),
    )

    _fiv_active_cycle.phase = "continental"
    save_fiv_cycle(_fiv_active_cycle)
    _fiv_active_cycle_data = _fiv_active_cycle.to_dict()

    return {
        "confederation": conf,
        "champion": cc.champion,
        "qualifiers": cc.qualifiers,
        "phase": cc.phase,
        "total_matches": len(cc.all_results),
    }


@app.post("/api/fiv/continental/sim-all")
async def fiv_sim_all_continental():
    """Sim all 5 continental championships."""
    global _fiv_active_cycle, _fiv_active_cycle_data

    if _fiv_active_cycle is None:
        raise HTTPException(status_code=404, detail="No active FIV cycle")

    loop = asyncio.get_event_loop()
    await loop.run_in_executor(_sim_executor, lambda: run_continental_phase(_fiv_active_cycle))
    # Persist rankings after continental phase so Rankings tab works
    if _fiv_active_cycle.rankings:
        save_fiv_rankings(_fiv_active_cycle.rankings)
    save_fiv_cycle(_fiv_active_cycle)
    _fiv_active_cycle_data = _fiv_active_cycle.to_dict()

    results = {}
    for conf_id, cc in _fiv_active_cycle.confederations_data.items():
        results[conf_id] = {
            "champion": cc.champion,
            "qualifiers": cc.qualifiers,
            "total_matches": len(cc.all_results),
        }

    return {"confederations": results, "phase": _fiv_active_cycle.phase}


@app.get("/api/fiv/continental/{conf}/standings")
def fiv_continental_standings(conf: str):
    """Get group tables and results for a continental championship."""
    data = _get_fiv_cycle_data()
    cc = data.get("confederations_data", {}).get(conf)
    if not cc:
        raise HTTPException(status_code=404, detail=f"Confederation '{conf}' not found")
    return cc


@app.get("/api/fiv/continental/{conf}/bracket")
def fiv_continental_bracket(conf: str):
    """Get knockout bracket for a continental championship."""
    data = _get_fiv_cycle_data()
    cc = data.get("confederations_data", {}).get(conf)
    if not cc:
        raise HTTPException(status_code=404, detail=f"Confederation '{conf}' not found")
    return {"knockout_rounds": cc.get("knockout_rounds", []), "champion": cc.get("champion")}


@app.get("/api/fiv/continental/{conf}/game/{match_id}")
def fiv_continental_game(conf: str, match_id: str):
    """Get full box score for a continental championship match."""
    data = _get_fiv_cycle_data()
    result = find_match_in_cycle(data, match_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Match '{match_id}' not found")
    return result


@app.post("/api/fiv/playoff/sim-all")
async def fiv_sim_playoff():
    """Sim the cross-confederation playoff."""
    global _fiv_active_cycle, _fiv_active_cycle_data

    if _fiv_active_cycle is None:
        raise HTTPException(status_code=404, detail="No active FIV cycle")

    loop = asyncio.get_event_loop()
    await loop.run_in_executor(_sim_executor, lambda: run_playoff_phase(_fiv_active_cycle))
    # Persist rankings after playoff phase
    if _fiv_active_cycle.rankings:
        save_fiv_rankings(_fiv_active_cycle.rankings)
    save_fiv_cycle(_fiv_active_cycle)
    _fiv_active_cycle_data = _fiv_active_cycle.to_dict()

    return {
        "qualifiers": _fiv_active_cycle.playoff.qualifiers if _fiv_active_cycle.playoff else [],
        "phase": _fiv_active_cycle.phase,
    }


@app.post("/api/fiv/worldcup/draw")
def fiv_world_cup_draw():
    """Generate World Cup group draw."""
    global _fiv_active_cycle, _fiv_active_cycle_data

    if _fiv_active_cycle is None:
        raise HTTPException(status_code=404, detail="No active FIV cycle")

    from engine.fiv import create_world_cup, draw_world_cup_groups

    continental_qualifiers = {}
    for conf_id, cc in _fiv_active_cycle.confederations_data.items():
        continental_qualifiers[conf_id] = cc.qualifiers

    playoff_qualifiers = _fiv_active_cycle.playoff.qualifiers if _fiv_active_cycle.playoff else []

    wc = create_world_cup(
        continental_qualifiers, playoff_qualifiers,
        _fiv_active_cycle.host_nation or "USA",
        _fiv_active_cycle.rankings,
    )
    draw_world_cup_groups(wc, _fiv_active_cycle.national_teams)
    _fiv_active_cycle.world_cup = wc
    _fiv_active_cycle.phase = "wc_draw"

    save_fiv_cycle(_fiv_active_cycle)
    _fiv_active_cycle_data = _fiv_active_cycle.to_dict()

    return {
        "teams": wc.teams,
        "seed_pots": wc.seed_pots,
        "groups": [g.to_dict() for g in wc.groups],
        "phase": _fiv_active_cycle.phase,
    }


@app.post("/api/fiv/worldcup/sim-stage")
async def fiv_sim_world_cup_stage():
    """Sim the entire current World Cup stage (groups or knockout)."""
    global _fiv_active_cycle, _fiv_active_cycle_data

    if _fiv_active_cycle is None:
        raise HTTPException(status_code=404, detail="No active FIV cycle")

    wc = _fiv_active_cycle.world_cup
    if wc is None:
        raise HTTPException(status_code=400, detail="World Cup not yet created. Run draw first.")

    from engine.fiv import run_world_cup_group_stage, run_world_cup_knockout

    loop = asyncio.get_event_loop()
    if wc.phase in ("draw", "not_started"):
        await loop.run_in_executor(
            _sim_executor,
            lambda: run_world_cup_group_stage(wc, _fiv_active_cycle.national_teams, _fiv_active_cycle.rankings),
        )
        _fiv_active_cycle.phase = "wc_groups"
    elif wc.phase == "groups":
        await loop.run_in_executor(
            _sim_executor,
            lambda: run_world_cup_knockout(wc, _fiv_active_cycle.national_teams, _fiv_active_cycle.rankings),
        )
        _fiv_active_cycle.phase = "completed"
        if _fiv_active_cycle.rankings:
            _fiv_active_cycle.rankings.history.append({
                "cycle": _fiv_active_cycle.cycle_number,
                "snapshot": _fiv_active_cycle.rankings.snapshot(),
                "champion": wc.champion,
            })
            # Cap history to prevent unbounded growth
            if len(_fiv_active_cycle.rankings.history) > 20:
                _fiv_active_cycle.rankings.history = _fiv_active_cycle.rankings.history[-20:]
            save_fiv_rankings(_fiv_active_cycle.rankings)

    save_fiv_cycle(_fiv_active_cycle)
    _fiv_active_cycle_data = _fiv_active_cycle.to_dict()

    # Auto-sync FIV results to linked CVL dynasty career tracker
    if _fiv_active_cycle.phase == "completed" and _fiv_active_cycle.cvl_season_id:
        try:
            _auto_sync_fiv_to_dynasty(_fiv_active_cycle)
        except Exception:
            pass  # Best-effort — don't break the FIV flow

    return {
        "phase": wc.phase,
        "champion": wc.champion,
        "total_matches": len(wc.all_results),
    }


def _auto_sync_fiv_to_dynasty(cycle):
    """Auto-sync completed FIV cycle stats to the linked CVL dynasty."""
    sid = cycle.cvl_season_id
    if sid not in sessions:
        return
    sess = sessions[sid]
    dynasty = sess.get("dynasty")
    if not dynasty:
        return

    from engine.player_career_tracker import PlayerCareerTracker
    tracker = getattr(dynasty, "career_tracker", None)
    if not tracker:
        tracker = PlayerCareerTracker()
        dynasty.career_tracker = tracker

    player_stats = {}
    for nation_code, nt in cycle.national_teams.items():
        for ntp in nt.roster:
            pname = ntp.player.name
            player_stats[pname] = {
                "nation": nation_code,
                "caps": ntp.caps,
                "games": ntp.caps,
                "yards": ntp.career_international_stats.get("yards", 0),
                "tds": ntp.career_international_stats.get("tds", 0),
                "competition": "FIV",
                "world_cup": True,
            }

    tracker.record_fiv_cycle(player_stats, dynasty.current_year)

    from engine.db import save_dynasty as db_save_dynasty
    db_save_dynasty(dynasty, save_key=sid)


@app.post("/api/fiv/sync-to-dynasty/{session_id}")
def fiv_sync_to_dynasty(session_id: str):
    """Record FIV cycle player stats into a dynasty's career tracker.

    Call after an FIV cycle completes to update alumni profiles with
    international career data (caps, yards, TDs, national team).
    """
    if not _fiv_active_cycle:
        raise HTTPException(404, "No active FIV cycle")

    sess = _get_session(session_id)
    dynasty = sess.get("dynasty")
    if not dynasty:
        raise HTTPException(400, "Session has no dynasty")

    from engine.player_career_tracker import PlayerCareerTracker
    tracker = getattr(dynasty, "career_tracker", None)
    if not tracker:
        tracker = PlayerCareerTracker()
        dynasty.career_tracker = tracker

    cycle = _fiv_active_cycle
    year = dynasty.current_year

    # Build player stats from national team rosters and game results
    player_stats = {}
    for nation_code, nt in cycle.national_teams.items():
        for ntp in nt.roster:
            pname = ntp.player.name
            player_stats[pname] = {
                "nation": nation_code,
                "caps": ntp.caps,
                "games": ntp.caps,
                "yards": ntp.career_international_stats.get("yards", 0),
                "tds": ntp.career_international_stats.get("tds", 0),
                "competition": "FIV",
                "world_cup": cycle.world_cup is not None and cycle.phase == "completed",
            }

    tracker.record_fiv_cycle(player_stats, year)

    # Persist
    from engine.db import save_dynasty as db_save_dynasty
    db_save_dynasty(dynasty, save_key=session_id)

    return {
        "synced_players": len(player_stats),
        "dynasty": dynasty.dynasty_name,
        "year": year,
    }


@app.get("/api/fiv/worldcup/groups")
def fiv_world_cup_groups():
    """Get World Cup group tables and results."""
    data = _get_fiv_cycle_data()
    wc = data.get("world_cup")
    if not wc:
        raise HTTPException(status_code=404, detail="No World Cup data")
    return {"groups": wc.get("groups", []), "phase": wc.get("phase")}


@app.get("/api/fiv/worldcup/bracket")
def fiv_world_cup_bracket():
    """Get World Cup knockout bracket."""
    data = _get_fiv_cycle_data()
    wc = data.get("world_cup")
    if not wc:
        raise HTTPException(status_code=404, detail="No World Cup data")
    return {
        "knockout_rounds": wc.get("knockout_rounds", []),
        "champion": wc.get("champion"),
        "third_place": wc.get("third_place"),
    }


@app.get("/api/fiv/worldcup/game/{match_id}")
def fiv_world_cup_game(match_id: str):
    """Get full box score for a World Cup match."""
    data = _get_fiv_cycle_data()
    result = find_match_in_cycle(data, match_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Match '{match_id}' not found")
    return result


@app.get("/api/fiv/worldcup/stats")
def fiv_world_cup_stats():
    """Get World Cup tournament stat leaders."""
    global _fiv_active_cycle

    data = _get_fiv_cycle_data()
    wc = data.get("world_cup")
    if not wc:
        raise HTTPException(status_code=404, detail="No World Cup data")

    # Compute full stat leaders from the live cycle object (has MatchResult objs)
    leaders = None
    if _fiv_active_cycle and _fiv_active_cycle.world_cup:
        from engine.fiv import compute_tournament_stat_leaders
        leaders = compute_tournament_stat_leaders(_fiv_active_cycle.world_cup.all_results)

    return {
        "golden_boot": wc.get("golden_boot"),
        "mvp": wc.get("mvp"),
        "leaders": leaders,
    }


@app.get("/api/fiv/continental/{conf}/stats")
def fiv_continental_stats(conf: str):
    """Get tournament stat leaders for a continental championship."""
    global _fiv_active_cycle

    if _fiv_active_cycle is None:
        raise HTTPException(status_code=404, detail="No active FIV cycle in memory")

    cc = _fiv_active_cycle.confederations_data.get(conf)
    if not cc:
        raise HTTPException(status_code=404, detail=f"Confederation '{conf}' not found")

    from engine.fiv import compute_tournament_stat_leaders
    leaders = compute_tournament_stat_leaders(cc.all_results)
    return {
        "confederation": conf,
        "champion": cc.champion,
        "leaders": leaders,
    }


@app.get("/api/fiv/match/{match_id}")
def fiv_match_detail(match_id: str):
    """Get full match detail (box score) for any FIV match by ID."""
    data = _get_fiv_cycle_data()
    result = find_match_in_cycle(data, match_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Match '{match_id}' not found")
    return result


@app.get("/api/fiv/team/{nation_code}")
def fiv_team_detail(nation_code: str):
    """Get national team roster and stats."""
    data = _get_fiv_cycle_data()
    teams = data.get("national_teams", {})
    if nation_code not in teams:
        raise HTTPException(status_code=404, detail=f"Nation '{nation_code}' not found")
    return teams[nation_code]


@app.get("/api/fiv/cycles")
def fiv_list_cycles():
    """List all completed FIV cycles."""
    cycles = list_fiv_cycles()
    return {"cycles": cycles}


def _get_fiv_cycle_data() -> dict:
    """Get active FIV cycle data (from memory or DB)."""
    global _fiv_active_cycle_data
    if _fiv_active_cycle_data:
        return _fiv_active_cycle_data
    data = load_fiv_cycle()
    if data is None:
        raise HTTPException(status_code=404, detail="No active FIV cycle")
    _fiv_active_cycle_data = data
    return data


# ── Pixel-art face pool generation ─────────────────────────────────────

@app.get("/generate-face-pool")
@app.post("/generate-face-pool")
async def generate_face_pool(count: int = 50, force: bool = False):
    """
    Generate the reusable pixel-art face pool via PixelLab API.

    Creates face_000.png … face_N.png in stats_site/static/faces/.
    These persist across dynasty resets — any player maps to a face via hash.

    GET-friendly so you can trigger from a browser:
      http://localhost:5000/generate-face-pool
      http://localhost:5000/generate-face-pool?count=50

    API key loaded from PIXELLAB_API_KEY environment variable (set via Fly.io secrets).
    """
    from engine.face_generator import generate_pool, get_pool_size

    api_key = _load_pixellab_key()
    if not api_key:
        raise HTTPException(400,
            "No PixelLab API key found. "
            "Set PIXELLAB_API_KEY via: fly secrets set PIXELLAB_API_KEY=your-key")

    face_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            "stats_site", "static", "faces")
    existing = get_pool_size(face_dir)

    results = await generate_pool(
        count=count, faces_dir=face_dir, api_key=api_key, force=force,
    )

    # Bust the cached pool size in the stats router
    try:
        import stats_site.router as _sr
        _sr._face_pool_size = None
    except Exception:
        pass

    return {
        "message": f"Face pool: {existing} existed, now generating up to {count}",
        "generated": len(results["generated"]),
        "skipped": len(results["skipped"]),
        "failed": len(results["failed"]),
        "errors": results["failed"][:10],
    }


@app.get("/face-pool-status")
def face_pool_status():
    """Check how many faces are in the pool."""
    from engine.face_generator import get_pool_size
    face_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            "stats_site", "static", "faces")
    return {"pool_size": get_pool_size(face_dir)}


@app.get("/download-face-pool")
def download_face_pool():
    """Download all generated face PNGs as a zip file.

    Hit this after generating faces on Fly.io to pull them back into the repo:
        curl -o faces.zip https://your-app.fly.dev/download-face-pool
        unzip -o faces.zip -d stats_site/static/faces/
    """
    import io
    import zipfile
    from pathlib import Path

    face_dir = Path(os.path.dirname(os.path.dirname(__file__))) / "stats_site" / "static" / "faces"
    pngs = sorted(face_dir.glob("face_*.png"))
    if not pngs:
        raise HTTPException(404, "No faces generated yet. Call /generate-face-pool first.")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in pngs:
            zf.write(p, p.name)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=faces.zip"},
    )


# ── Pixel-art stadium pool generation ─────────────────────────────────

@app.get("/generate-stadium-pool")
@app.post("/generate-stadium-pool")
async def generate_stadium_pool(count: int = 75, force: bool = False):
    """
    Generate the reusable pixel-art stadium pool via PixelLab API.

    Creates stadium_000.png … stadium_N.png in stats_site/static/stadiums/.
    Now generates at 200x200 with highly detailed 16-bit style art.

    GET-friendly:
      http://localhost:5000/generate-stadium-pool
      http://localhost:5000/generate-stadium-pool?count=75&force=true
    """
    from engine.stadium_generator import generate_pool, get_pool_size

    api_key = _load_pixellab_key()
    if not api_key:
        raise HTTPException(400,
            "No PixelLab API key found. "
            "Set PIXELLAB_API_KEY via: fly secrets set PIXELLAB_API_KEY=your-key")

    stadium_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                               "stats_site", "static", "stadiums")
    existing = get_pool_size(stadium_dir)

    results = await generate_pool(
        count=count, stadiums_dir=stadium_dir, api_key=api_key, force=force,
    )

    try:
        import stats_site.router as _sr
        _sr._stadium_pool_size = None
    except Exception:
        pass

    return {
        "message": f"Stadium pool: {existing} existed, now generating up to {count}",
        "generated": len(results["generated"]),
        "skipped": len(results["skipped"]),
        "failed": len(results["failed"]),
        "errors": results["failed"][:10],
    }


@app.get("/stadium-pool-status")
def stadium_pool_status():
    """Check how many stadiums are in the pool."""
    from engine.stadium_generator import get_pool_size
    stadium_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                               "stats_site", "static", "stadiums")
    return {"pool_size": get_pool_size(stadium_dir)}


@app.get("/download-stadium-pool")
def download_stadium_pool():
    """Download all generated stadium PNGs as a zip file."""
    import io
    import zipfile
    from pathlib import Path

    stadium_dir = Path(os.path.dirname(os.path.dirname(__file__))) / "stats_site" / "static" / "stadiums"
    pngs = sorted(stadium_dir.glob("stadium_*.png"))
    if not pngs:
        raise HTTPException(404, "No stadiums generated yet. Call /generate-stadium-pool first.")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in pngs:
            zf.write(p, p.name)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=stadiums.zip"},
    )


# ── Pixel-art team banner pool generation ──────────────────────────────

@app.get("/generate-banner-pool")
@app.post("/generate-banner-pool")
async def generate_banner_pool(count: int = 100, force: bool = False):
    """
    Generate the reusable pixel-art team banner pool via PixelLab API.

    Creates banner_000.png … banner_N.png in stats_site/static/banners/.
    Banners are 320x128 wide panoramic images for team page headers.

    GET-friendly:
      http://localhost:5000/generate-banner-pool
      http://localhost:5000/generate-banner-pool?count=100&force=true
    """
    from engine.banner_generator import generate_pool, get_pool_size

    api_key = _load_pixellab_key()
    if not api_key:
        raise HTTPException(400,
            "No PixelLab API key found. "
            "Set PIXELLAB_API_KEY via: fly secrets set PIXELLAB_API_KEY=your-key")

    banner_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                              "stats_site", "static", "banners")
    existing = get_pool_size(banner_dir)

    results = await generate_pool(
        count=count, banners_dir=banner_dir, api_key=api_key, force=force,
    )

    try:
        import stats_site.router as _sr
        _sr._banner_pool_size = None
    except Exception:
        pass

    return {
        "message": f"Banner pool: {existing} existed, now generating up to {count}",
        "generated": len(results["generated"]),
        "skipped": len(results["skipped"]),
        "failed": len(results["failed"]),
        "errors": results["failed"][:10],
    }


@app.get("/generate-teambanner-pool")
@app.post("/generate-teambanner-pool")
async def generate_school_banners(count: int = 20, force: bool = False):
    """One PixelLab banner per school, in the school's own colors, with no
    lettering. `count` caps how many new ones this run makes, to spend
    credits a few at a time. Schools that already have one are skipped."""
    import glob
    import json as _json
    from engine.banner_generator import generate_team_banners, team_banner_path
    api_key = _load_pixellab_key()
    if not api_key:
        raise HTTPException(400, "No PixelLab API key found. Set PIXELLAB_API_KEY first.")
    banner_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "stats_site", "static", "banners")
    teams = []
    for path in sorted(glob.glob(os.path.join(TEAMS_DIR, "*.json"))):
        try:
            info = _json.load(open(path)).get("team_info", {})
        except Exception:
            continue
        name = info.get("school") or info.get("school_name")
        if not name or (not force and team_banner_path(name, banner_dir).is_file()):
            continue
        colors = [c for c in (info.get("colors") or []) if isinstance(c, str)]
        teams.append((name, " and ".join(colors[:2]) or "school colors"))
        if len(teams) >= max(1, count):
            break
    results = await generate_team_banners(teams, banners_dir=banner_dir, api_key=api_key, force=force)
    return {"generated": len(results["generated"]), "skipped": len(results["skipped"]),
            "failed": len(results["failed"]),
            "errors": [{"index": e["team"], "error": e["error"]} for e in results["failed"][:10]]}


@app.get("/banner-pool-status")
def banner_pool_status():
    """Check how many banners are in the pool."""
    from engine.banner_generator import get_pool_size
    banner_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                              "stats_site", "static", "banners")
    return {"pool_size": get_pool_size(banner_dir)}


@app.get("/download-banner-pool")
def download_banner_pool():
    """Download all generated banner PNGs as a zip file."""
    import io
    import zipfile
    from pathlib import Path

    banner_dir = Path(os.path.dirname(os.path.dirname(__file__))) / "stats_site" / "static" / "banners"
    pngs = sorted(banner_dir.glob("banner_*.png"))
    if not pngs:
        raise HTTPException(404, "No banners generated yet. Call /generate-banner-pool first.")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in pngs:
            zf.write(p, p.name)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=banners.zip"},
    )


# ── Pixel-art coach face pool generation ───────────────────────────────

@app.get("/generate-coach_face-pool")
@app.post("/generate-coach_face-pool")
async def generate_coach_face_pool(count: int = 150, force: bool = False):
    """
    Generate pixel-art coach face pool via PixelLab API.

    Creates coach_m_000.png … coach_m_N.png and coach_f_000.png … coach_f_N.png
    in stats_site/static/coach_faces/.  `count` is per gender.

    GET-friendly:
      http://localhost:5000/generate-coach_face-pool
      http://localhost:5000/generate-coach_face-pool?count=150
    """
    from engine.coach_face_generator import generate_pool, get_pool_size

    api_key = _load_pixellab_key()
    if not api_key:
        raise HTTPException(400,
            "No PixelLab API key found. "
            "Set PIXELLAB_API_KEY via: fly secrets set PIXELLAB_API_KEY=your-key")

    coach_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                              "stats_site", "static", "coach_faces")
    existing = get_pool_size(coach_dir)

    results = await generate_pool(
        count=count, faces_dir=coach_dir, api_key=api_key, force=force,
    )

    try:
        import stats_site.router as _sr
        _sr._coach_face_pool_files = None
    except Exception:
        pass

    return {
        "message": f"Coach face pool: {existing} existed, now generating up to {count} per gender",
        "generated": len(results["generated"]),
        "skipped": len(results["skipped"]),
        "failed": len(results["failed"]),
        "errors": results["failed"][:10],
    }


@app.get("/coach_face-pool-status")
def coach_face_pool_status():
    """Check how many coach faces are in the pool."""
    from engine.coach_face_generator import get_pool_size
    coach_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                              "stats_site", "static", "coach_faces")
    return get_pool_size(coach_dir)


@app.get("/download-coach_face-pool")
def download_coach_face_pool():
    """Download all generated coach face PNGs as a zip file."""
    import io
    import zipfile
    from pathlib import Path

    coach_dir = Path(os.path.dirname(os.path.dirname(__file__))) / "stats_site" / "static" / "coach_faces"
    pngs = sorted(coach_dir.glob("coach_*.png"))
    if not pngs:
        raise HTTPException(404, "No coach faces generated yet. Call /generate-coach_face-pool first.")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in pngs:
            zf.write(p, p.name)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=coach_faces.zip"},
    )


# ── Pixel-art referee face pool generation ─────────────────────────────

@app.get("/generate-referee-pool")
@app.post("/generate-referee-pool")
async def generate_referee_pool(count: int = 300, force: bool = False):
    """
    Generate pixel-art referee face pool via PixelLab API.

    Creates ref_000.png … ref_N.png in stats_site/static/referees/.

    GET-friendly:
      http://localhost:5000/generate-referee-pool
      http://localhost:5000/generate-referee-pool?count=300
    """
    from engine.referee_generator import generate_pool, get_pool_size

    api_key = _load_pixellab_key()
    if not api_key:
        raise HTTPException(400,
            "No PixelLab API key found. "
            "Set PIXELLAB_API_KEY via: fly secrets set PIXELLAB_API_KEY=your-key")

    ref_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            "stats_site", "static", "referees")
    existing = get_pool_size(ref_dir)

    results = await generate_pool(
        count=count, refs_dir=ref_dir, api_key=api_key, force=force,
    )

    try:
        import stats_site.router as _sr
        _sr._ref_pool_size = None
    except Exception:
        pass

    return {
        "message": f"Referee pool: {existing} existed, now generating up to {count}",
        "generated": len(results["generated"]),
        "skipped": len(results["skipped"]),
        "failed": len(results["failed"]),
        "errors": results["failed"][:10],
    }


@app.get("/referee-pool-status")
def referee_pool_status():
    """Check how many referee faces are in the pool."""
    from engine.referee_generator import get_pool_size
    ref_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            "stats_site", "static", "referees")
    return {"pool_size": get_pool_size(ref_dir)}


@app.get("/download-referee-pool")
def download_referee_pool():
    """Download all generated referee face PNGs as a zip file."""
    import io
    import zipfile
    from pathlib import Path

    ref_dir = Path(os.path.dirname(os.path.dirname(__file__))) / "stats_site" / "static" / "referees"
    pngs = sorted(ref_dir.glob("ref_*.png"))
    if not pngs:
        raise HTTPException(404, "No referee faces generated yet. Call /generate-referee-pool first.")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in pngs:
            zf.write(p, p.name)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=referees.zip"},
    )


# ═══════════════════════════════════════════════════════════════════════
# MY TEAM — ROSTER BUILDER  (Pre-season NIL + Portal + Recruiting)
# ═══════════════════════════════════════════════════════════════════════

def _get_my_team_session(session_id: str = ""):
    """Find the session + human team for the roster builder.

    If session_id is empty, uses the first session with a season.
    Returns (session, session_id, team_name, season).
    """
    if session_id and session_id in sessions:
        sess = sessions[session_id]
    else:
        # Find first session with a season
        for sid, sess in sessions.items():
            if sess.get("season") is not None:
                session_id = sid
                break
        else:
            raise HTTPException(400, "No active session found")

    season = sess.get("season")
    if not season:
        raise HTTPException(400, "No season in this session")

    # Determine human team
    team_name = sess.get("portal_human_team", "")
    if not team_name:
        human_teams = sess.get("human_teams", [])
        if human_teams:
            team_name = human_teams[0]
    dynasty = sess.get("dynasty")
    if not team_name and dynasty and hasattr(dynasty, "coach"):
        team_name = dynasty.coach.team_name

    # Last resort: if only one session and we still have no team,
    # pick the first team alphabetically so the user can at least try it
    if not team_name or team_name not in season.teams:
        if season.teams:
            team_name = sorted(season.teams.keys())[0]
            sess["portal_human_team"] = team_name
        else:
            raise HTTPException(400, "No human team found in session")

    return sess, session_id, team_name, season


def _ensure_roster_builder(sess, session_id: str, team_name: str, season):
    """Lazily initialize the roster builder state on the session."""
    if sess.get("roster_builder"):
        return sess["roster_builder"]

    import random as _rnd
    from engine.transfer_portal import estimate_prestige_from_roster, generate_quick_portal
    from engine.nil_system import generate_nil_budget, NILProgram, assess_retention_risks
    from engine.player_card import player_to_card

    team = season.teams[team_name]
    roster_cards = [player_to_card(p, team_name) for p in team.players]
    prestige = estimate_prestige_from_roster(team.players)
    rng = _rnd.Random(stable_hash(session_id) % 999999)

    # Generate NIL budget
    budget = generate_nil_budget(prestige=prestige, rng=rng)
    nil_program = NILProgram(team_name=team_name, annual_budget=budget)
    nil_program.auto_allocate()

    # Assess retention risks
    risks = assess_retention_risks(roster_cards, team_prestige=prestige, team_wins=5, rng=rng)

    # Generate portal (larger pool for competitive bidding)
    portal = generate_quick_portal(
        team_names=list(season.teams.keys()),
        year=2027,
        size=80,
        prestige=prestige,
        rng=rng,
    )
    sess["quick_portal"] = portal
    sess["portal_human_team"] = team_name

    # Portal round state — timed trading engine
    builder = {
        "team_name": team_name,
        "prestige": prestige,
        "nil_program": nil_program,
        "retention_risks": risks,
        "retained_players": [],     # player_ids locked down
        "portal": portal,
        "portal_round": 0,          # current round (0 = not started)
        "portal_max_rounds": 5,     # total rounds
        "portal_bids": {},          # entry_index -> {"amount": float, "team": str}
        "portal_results": [],       # results after each round
        "phase": "dashboard",       # dashboard -> retention -> portal -> recruiting -> finalize
        "roster_cards": roster_cards,
        "scouting_points": 30,
        "scholarship_offers": [],   # recruit_ids offered
        "signed_recruits": [],      # recruit_ids signed
        "max_offers": 15,
    }

    # Seed career backstories so player cards feel lived-in
    for card in roster_cards:
        _seed_player_backstory(card, team_name, current_year=2026, rng=rng)

    sess["roster_builder"] = builder
    return builder


@app.get("/sessions/{session_id}/my-team")
def my_team_dashboard(session_id: str = ""):
    """Get the roster builder dashboard: roster, budget, position gaps."""
    sess, session_id, team_name, season = _get_my_team_session(session_id)
    builder = _ensure_roster_builder(sess, session_id, team_name, season)

    nil = builder["nil_program"]
    team = season.teams[team_name]

    # Position breakdown
    from engine.player_card import player_to_card
    from engine.game_engine import preview_midfield_lines
    _tracker = sess.get("injury_tracker")
    _unavail = set()
    if _tracker:
        try:
            _unavail = _tracker.get_unavailable_names(team_name, season.get_last_completed_week())
        except Exception:
            _unavail = set()
    line_map = preview_midfield_lines(team, _unavail)
    pos_counts = {}
    roster_data = []
    for p in team.players:
        card = player_to_card(p, team_name)
        pos_counts[card.position] = pos_counts.get(card.position, 0) + 1
        roster_data.append({
            "player_id": card.player_id,
            "name": card.full_name,
            "position": card.position,
            "overall": card.overall,
            "potential": card.potential,
            "year": card.year,
            "speed": card.speed,
            "power": card.power,
            "agility": card.agility,
            "stamina": getattr(p, "stamina", 0),
            "work_rate": getattr(p, "work_rate_rating", 0),
            **line_map.get(p.name, {"line": None, "def_specialist": False}),
        })

    roster_data.sort(key=lambda x: -x["overall"])

    # Ideal roster template
    ideal = {"Viper": 3, "Zeroback": 3, "Halfback": 4, "Wingback": 4,
             "Slotback": 4, "Keeper": 3, "Offensive Line": 8, "Defensive Line": 7, **_EXPANSION_DEPTH}
    gaps = {}
    for pos, need in ideal.items():
        have = pos_counts.get(pos, 0)
        if have < need:
            gaps[pos] = need - have

    return {
        "session_id": session_id,
        "team_name": team_name,
        "prestige": builder["prestige"],
        "phase": builder["phase"],
        "roster": roster_data,
        "roster_size": len(team.players),
        "position_counts": pos_counts,
        "position_gaps": gaps,
        "nil_budget": {
            "annual_budget": nil.annual_budget,
            "recruiting_pool": nil.recruiting_pool,
            "portal_pool": nil.portal_pool,
            "retention_pool": nil.retention_pool,
            "recruiting_remaining": nil.recruiting_remaining,
            "portal_remaining": nil.portal_remaining,
            "retention_remaining": nil.retention_remaining,
        },
        "retention_risks_count": len(builder["retention_risks"]),
        "portal_size": len(builder["portal"].entries),
        "portal_round": builder["portal_round"],
        "portal_max_rounds": builder["portal_max_rounds"],
        "transfer_cap": builder["portal"].transfer_cap,
    }


@app.get("/sessions/{session_id}/my-team/retention")
def my_team_retention(session_id: str = ""):
    """Get at-risk players and retention options."""
    sess, session_id, team_name, season = _get_my_team_session(session_id)
    builder = _ensure_roster_builder(sess, session_id, team_name, season)

    nil = builder["nil_program"]
    risks = []
    for r in builder["retention_risks"]:
        retained = r.player_id in builder["retained_players"]
        risks.append({
            **r.to_dict(),
            "retained": retained,
        })

    return {
        "risks": risks,
        "retention_remaining": nil.retention_remaining,
        "retention_pool": nil.retention_pool,
        "retained_count": len(builder["retained_players"]),
    }


@app.post("/sessions/{session_id}/my-team/retention/lock")
def my_team_retention_lock(session_id: str, req: MyTeamRetainRequest):
    """Lock down an at-risk player with NIL retention money."""
    sess, session_id, team_name, season = _get_my_team_session(session_id)
    builder = _ensure_roster_builder(sess, session_id, team_name, season)
    nil = builder["nil_program"]

    if req.player_id in builder["retained_players"]:
        raise HTTPException(400, "Player already retained")

    deal = nil.make_deal("retention", req.player_id, req.player_id, req.amount)
    if not deal:
        raise HTTPException(400, "Not enough retention budget")

    builder["retained_players"].append(req.player_id)

    return {
        "retained": True,
        "player_id": req.player_id,
        "amount": req.amount,
        "retention_remaining": nil.retention_remaining,
    }


@app.get("/sessions/{session_id}/my-team/portal")
def my_team_portal(session_id: str = ""):
    """Get portal state: available players, current round, bids."""
    sess, session_id, team_name, season = _get_my_team_session(session_id)
    builder = _ensure_roster_builder(sess, session_id, team_name, season)
    portal = builder["portal"]
    nil = builder["nil_program"]

    available = []
    for i, e in enumerate(portal.entries):
        if e.committed_to or e.withdrawn:
            continue
        d = _serialize_portal_entry(e)
        d["global_index"] = i
        # Show if human has a pending bid
        bid = builder["portal_bids"].get(i)
        d["my_bid"] = bid["amount"] if bid else None
        available.append(d)

    committed = []
    for e in portal.entries:
        if e.committed_to == team_name:
            committed.append(_serialize_portal_entry(e))

    return {
        "available": available,
        "committed": committed,
        "round": builder["portal_round"],
        "max_rounds": builder["portal_max_rounds"],
        "transfer_cap": portal.transfer_cap,
        "transfers_remaining": portal.transfers_remaining(team_name),
        "portal_remaining": nil.portal_remaining,
        "results": builder["portal_results"],
    }


@app.post("/sessions/{session_id}/my-team/portal/bid")
def my_team_portal_bid(session_id: str, req: MyTeamPortalBidRequest):
    """Place or update a bid on a portal player for the current round."""
    sess, session_id, team_name, season = _get_my_team_session(session_id)
    builder = _ensure_roster_builder(sess, session_id, team_name, season)
    portal = builder["portal"]

    if req.entry_index < 0 or req.entry_index >= len(portal.entries):
        raise HTTPException(400, "Invalid entry index")

    entry = portal.entries[req.entry_index]
    if entry.committed_to or entry.withdrawn:
        raise HTTPException(400, "Player no longer available")

    if portal.transfers_remaining(team_name) <= 0:
        raise HTTPException(400, "Transfer cap reached")

    nil = builder["nil_program"]
    if req.nil_amount > nil.portal_remaining:
        raise HTTPException(400, f"Bid exceeds portal budget (${nil.portal_remaining:,.0f} remaining)")

    builder["portal_bids"][req.entry_index] = {
        "amount": req.nil_amount,
        "team": team_name,
    }

    return {
        "bid_placed": True,
        "entry_index": req.entry_index,
        "amount": req.nil_amount,
        "portal_remaining": nil.portal_remaining,
    }


@app.post("/sessions/{session_id}/my-team/portal/advance")
def my_team_portal_advance(session_id: str):
    """Advance to the next portal round. CPU teams make bids, players decide."""
    import random as _rnd
    sess, session_id, team_name, season = _get_my_team_session(session_id)
    builder = _ensure_roster_builder(sess, session_id, team_name, season)
    portal = builder["portal"]
    nil = builder["nil_program"]
    rng = _rnd.Random(stable_hash(session_id) + builder["portal_round"])

    if builder["portal_round"] >= builder["portal_max_rounds"]:
        raise HTTPException(400, "All portal rounds completed")

    builder["portal_round"] += 1
    round_num = builder["portal_round"]
    round_results = []

    # CPU teams make offers on available players
    cpu_teams = [t for t in season.teams if t != team_name]
    prestige_map = {}
    for t in cpu_teams:
        from engine.transfer_portal import estimate_prestige_from_roster
        prestige_map[t] = estimate_prestige_from_roster(season.teams[t].players)

    available_entries = [(i, e) for i, e in enumerate(portal.entries)
                         if not e.committed_to and not e.withdrawn]

    # Each round, CPU teams compete for available players
    # Tiered interest: elite players draw 7-10 teams, low-tier 1-3
    cpu_offers_this_round = {}

    for idx, entry in available_entries:
        card = entry.player_card
        # Nearly all players attract interest
        if rng.random() > 0.98:
            continue

        ovr = card.overall
        if ovr >= 75:
            n_interested = rng.randint(7, min(10, len(cpu_teams)))
        elif ovr >= 65:
            n_interested = rng.randint(5, min(7, len(cpu_teams)))
        elif ovr >= 55:
            n_interested = rng.randint(4, min(6, len(cpu_teams)))
        elif ovr >= 45:
            n_interested = rng.randint(3, min(5, len(cpu_teams)))
        else:
            n_interested = rng.randint(1, min(3, len(cpu_teams)))

        if n_interested == 0:
            continue
        interested = rng.sample(cpu_teams, n_interested)

        # Get coaching quality for CPU teams
        def _cpu_coaching(t):
            try:
                staffs = getattr(season, "coaching_staffs", {}) or {}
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
            coaching = _cpu_coaching(t)
            # Decision: prestige (35%) + coaching (25%) + NIL/culture (20%) + geo (20%)
            score = (p * 0.35
                    + coaching * 0.25
                    + rng.uniform(8, 30)
                    + rng.uniform(8, 25))
            if score > best_score:
                best_score = score
                best_cpu = t

        if best_cpu:
            cpu_offers_this_round[idx] = {"team": best_cpu, "score": best_score}

    # Resolve: for each player with bids, compare human bid vs CPU offers
    for idx, entry in available_entries:
        human_bid = builder["portal_bids"].get(idx)
        cpu_offer = cpu_offers_this_round.get(idx)

        if not human_bid and not cpu_offer:
            continue

        human_score = 0
        if human_bid:
            p = builder["prestige"]
            coaching = _cpu_coaching(team_name)
            nil_factor = min(25, (human_bid["amount"] / max(1, nil.portal_pool)) * 35)
            human_score = (p * 0.35
                          + coaching * 0.25
                          + nil_factor
                          + rng.uniform(8, 25)
                          + rng.uniform(-3, 8))

        cpu_score = cpu_offer["score"] if cpu_offer else 0

        # Low threshold = 20-30 signings per round
        commit_threshold = max(0, 18 - round_num * 4)

        winner = None
        if human_score > cpu_score and human_score > commit_threshold and human_bid:
            winner = team_name
        elif cpu_score > commit_threshold and (not human_bid or cpu_score > human_score) and cpu_offer:
            winner = cpu_offer["team"]
        elif round_num >= builder["portal_max_rounds"]:
            # Last round: players just pick the best offer
            if human_score > cpu_score and human_bid:
                winner = team_name
            elif cpu_offer:
                winner = cpu_offer["team"]

        if winner:
            entry.committed_to = winner
            result = {
                "player_name": entry.player_card.full_name,
                "position": entry.player_card.position,
                "overall": entry.player_card.overall,
                "destination": winner,
                "round": round_num,
                "is_human": winner == team_name,
            }

            if winner == team_name and human_bid:
                # Charge NIL budget
                nil.make_deal("portal", entry.player_card.player_id,
                             entry.player_card.full_name, human_bid["amount"])
                # Add to roster
                from engine.game_engine import Player, assign_archetype
                card = entry.player_card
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

    # Clear bids for next round (bids are per-round)
    builder["portal_bids"] = {}
    builder["portal_results"].append({
        "round": round_num,
        "signings": round_results,
    })

    return {
        "round": round_num,
        "max_rounds": builder["portal_max_rounds"],
        "signings": round_results,
        "remaining_available": sum(1 for e in portal.entries if not e.committed_to and not e.withdrawn),
        "transfers_remaining": portal.transfers_remaining(team_name),
        "portal_remaining": nil.portal_remaining,
    }


@app.post("/sessions/{session_id}/my-team/finalize")
def my_team_finalize(session_id: str):
    """Finalize roster and set session to ready for simulation."""
    sess, session_id, team_name, season = _get_my_team_session(session_id)
    builder = sess.get("roster_builder")
    if not builder:
        raise HTTPException(400, "Roster builder not initialized")

    builder["phase"] = "ready"
    sess["phase"] = "regular"

    team = season.teams[team_name]
    return {
        "finalized": True,
        "team_name": team_name,
        "roster_size": len(team.players),
        "phase": "regular",
    }


@app.post("/sessions/{session_id}/my-team/simulate")
async def my_team_simulate(session_id: str):
    """Simulate the entire season in one shot."""
    sess, session_id, team_name, season = _get_my_team_session(session_id)

    if sess["phase"] != "regular":
        raise HTTPException(400, f"Cannot simulate in phase '{sess['phase']}'. Finalize roster first.")

    def _do_sim():
        season.simulate_season(generate_polls=True)

    loop = asyncio.get_event_loop()
    await loop.run_in_executor(_sim_executor, _do_sim)

    # Also simulate bowls and playoffs
    bowl_count = sess["config"].get("bowl_count", 4)
    playoff_size = sess["config"].get("playoff_size", 8)

    if bowl_count > 0 and hasattr(season, "run_bowls"):
        try:
            await loop.run_in_executor(_sim_executor, lambda: season.run_bowls())
        except Exception:
            pass

    if playoff_size > 0 and hasattr(season, "run_playoffs"):
        try:
            await loop.run_in_executor(_sim_executor, lambda: season.run_playoffs())
        except Exception:
            pass

    sess["phase"] = "complete"

    # Get human team results
    record = {"wins": 0, "losses": 0}
    if hasattr(season, "standings") and team_name in season.standings:
        rec = season.standings[team_name]
        record = {"wins": getattr(rec, "wins", 0), "losses": getattr(rec, "losses", 0)}

    return {
        "simulated": True,
        "team_name": team_name,
        "record": record,
        "phase": "complete",
    }


def _seed_player_backstory(card, team_name: str, current_year: int, rng):
    """Generate synthetic career history for a player based on their class year.

    Gives sophomores 1 past season, juniors 2, seniors 3, etc. — so every
    player card has stats and a team history that makes them feel real.
    """
    from engine.player_card import SeasonStats

    year_to_past_seasons = {
        "Freshman": 0, "Sophomore": 1, "Junior": 2, "Senior": 3, "Graduate": 4,
    }
    past_count = year_to_past_seasons.get(card.year, 0)
    if past_count == 0 or card.career_seasons:
        return  # Freshman or already has history

    card.current_team = team_name

    # Generate plausible past seasons
    for i in range(past_count):
        season_year = current_year - past_count + i
        # Younger seasons had slightly lower stats
        age_factor = 0.6 + (i / max(1, past_count)) * 0.4

        games = rng.randint(8, 14)
        ovr = card.overall

        # Position-appropriate stats
        is_skill = card.position in ("Viper", "Halfback", "Wingback", "Slotback", "Zeroback")
        is_line = card.position in ("Offensive Line", "Defensive Line")
        is_keeper = card.position == "Keeper"

        touches = int(rng.randint(30, 120) * age_factor) if is_skill else rng.randint(0, 15)
        yards = int(touches * rng.uniform(3.5, 7.0)) if touches > 0 else 0
        tds = int(touches * rng.uniform(0.03, 0.10)) if is_skill else 0
        fumbles = rng.randint(0, max(1, touches // 30)) if is_skill else 0

        tackles = int(rng.randint(15, 60) * age_factor) if is_line or is_keeper else rng.randint(0, 10)
        tfl = int(tackles * rng.uniform(0.05, 0.20)) if is_line else 0
        sacks = rng.randint(0, max(1, tfl // 2)) if is_line else 0

        kick_att = rng.randint(5, 30) if is_keeper or card.kicking > 65 else 0
        kick_makes = int(kick_att * rng.uniform(0.5, 0.85)) if kick_att > 0 else 0

        # Transfer history: ~15% chance they played elsewhere before
        if i == 0 and past_count >= 2 and rng.random() < 0.15:
            prev_team = rng.choice(["Previous School", "Junior College", "Transfer U"])
            origin_team = prev_team
            card.transfer_count = 1
        else:
            origin_team = team_name

        season = SeasonStats(
            season_year=season_year,
            team=origin_team,
            games_played=games,
            touches=touches,
            total_yards=yards,
            rushing_yards=int(yards * 0.7) if is_skill else 0,
            lateral_yards=int(yards * 0.3) if is_skill else 0,
            touchdowns=tds,
            fumbles=fumbles,
            tackles=tackles,
            tfl=tfl,
            sacks=sacks,
            kick_attempts=kick_att,
            kick_makes=kick_makes,
        )
        card.career_seasons.append(season)

    # Generate past awards for elite players
    if ovr >= 80 and past_count >= 2:
        if rng.random() < 0.4:
            card.career_awards.append({
                "year": current_year - 1,
                "award": "All-Conference" if ovr < 88 else "All-American",
                "team": team_name,
            })
    if ovr >= 85 and past_count >= 3:
        if rng.random() < 0.3:
            card.career_awards.append({
                "year": current_year - 2,
                "award": "All-Conference Honorable Mention",
                "team": team_name,
            })


@app.post("/sessions/{session_id}/my-team/run-it-back")
def my_team_run_it_back(session_id: str):
    """Advance to the next season: age players, graduate seniors, update prestige, reset roster builder."""
    import random as _rnd
    sess, session_id, team_name, season = _get_my_team_session(session_id)
    builder = sess.get("roster_builder")

    if sess["phase"] != "complete":
        raise HTTPException(400, "Season must be complete before running it back")

    from engine.player_card import player_to_card, card_to_player, SeasonStats
    from engine.development import apply_offseason_development, _next_year
    from engine.transfer_portal import estimate_prestige_from_roster
    from engine.nil_system import apply_season_end_regression

    rng = _rnd.Random(stable_hash(session_id) + 999)
    team = season.teams[team_name]

    # Get current season record
    wins = 0
    losses = 0
    if hasattr(season, "standings") and team_name in season.standings:
        rec = season.standings[team_name]
        wins = getattr(rec, "wins", 0)
        losses = getattr(rec, "losses", 0)

    is_champion = hasattr(season, "champion") and season.champion == team_name

    # 1. Convert players to cards for development
    cards = []
    for p in team.players:
        card = player_to_card(p, team_name)

        # Record this season's stats from the simulation
        game_stats = getattr(p, "_season_stats", None)
        if game_stats:
            card.career_seasons.append(game_stats)
        else:
            # Generate approximate stats from the season
            is_skill = card.position in ("Viper", "Halfback", "Wingback", "Slotback", "Zeroback")
            games = getattr(p, "season_games_played", wins + losses)
            if games == 0:
                games = wins + losses
            touches = rng.randint(20, 80) if is_skill else rng.randint(0, 10)
            yards = int(touches * rng.uniform(3.5, 6.5))
            card.career_seasons.append(SeasonStats(
                season_year=2026,
                team=team_name,
                games_played=games,
                touches=touches,
                total_yards=yards,
                touchdowns=int(touches * rng.uniform(0.03, 0.08)) if is_skill else 0,
                tackles=rng.randint(10, 45) if card.position in ("Defensive Line", "Keeper") else rng.randint(0, 8),
            ))

        cards.append(card)

    # 2. Apply development to each player (attribute growth + year advance)
    graduating = []
    returning = []
    for card in cards:
        if card.year in ("Senior", "Graduate"):
            graduating.append(card)
        else:
            apply_offseason_development(card, rng=rng)
            returning.append(card)

    # 3. Update prestige
    old_prestige = builder["prestige"] if builder else estimate_prestige_from_roster(team.players)
    new_prestige = apply_season_end_regression(old_prestige)
    if is_champion:
        new_prestige = min(99, new_prestige + 5)
    # Win/loss adjustment
    if wins > losses:
        new_prestige = min(99, new_prestige + min(5, (wins - losses)))
    elif losses > wins:
        new_prestige = max(1, new_prestige - min(5, (losses - wins)))

    # 4. Rebuild the roster from returning players
    new_players = []
    for card in returning:
        p = card_to_player(card)
        p.year = card.year  # Development already advanced the year
        new_players.append(p)

    # 5. Fill gaps with generated freshmen to get back toward 36
    from engine.game_engine import Player, assign_archetype
    from engine.recruiting import generate_single_recruit
    gap = max(0, 36 - len(new_players))
    for i in range(gap):
        recruit = generate_single_recruit(
            recruit_id=f"FR-{rng.randint(10000, 99999)}",
            rng=rng,
        )
        freshman = Player(
            number=max((p.number for p in new_players), default=0) + 1 + i,
            name=recruit.full_name,
            position=recruit.position,
            speed=recruit.true_speed, stamina=recruit.true_stamina,
            kicking=recruit.true_kicking, lateral_skill=recruit.true_lateral_skill,
            tackling=recruit.true_tackling, agility=recruit.true_agility,
            power=recruit.true_power, awareness=recruit.true_awareness,
            hands=recruit.true_hands, kick_power=recruit.true_kick_power,
            kick_accuracy=recruit.true_kick_accuracy,
            player_id=recruit.recruit_id,
            year="Freshman",
            potential=recruit.true_potential,
            development=recruit.true_development,
        )
        freshman.archetype = assign_archetype(freshman)
        new_players.append(freshman)

    # 6. Replace the team roster
    team.players = new_players

    # 7. Reset season state for next year
    # Clear schedule, standings, etc. but keep teams
    if hasattr(season, "schedule"):
        season.schedule = []
    if hasattr(season, "standings"):
        for t in season.standings:
            rec = season.standings[t]
            rec.wins = 0
            rec.losses = 0
            rec.ties = 0
            rec.points_for = 0
            rec.points_against = 0
            rec.conf_wins = 0
            rec.conf_losses = 0
    if hasattr(season, "champion"):
        season.champion = None
    if hasattr(season, "playoff_bracket"):
        season.playoff_bracket = []
    if hasattr(season, "bowl_games"):
        season.bowl_games = []
    if hasattr(season, "polls"):
        season.polls = {}

    # Regenerate schedule
    if hasattr(season, "generate_schedule"):
        games_per_team = sess["config"].get("games_per_team", 12)
        try:
            season.generate_schedule(games_per_team=games_per_team)
        except Exception:
            pass

    # 8. Clear roster builder so it reinitializes with new prestige
    sess["roster_builder"] = None
    sess["quick_portal"] = None
    sess["phase"] = "setup"

    return {
        "advanced": True,
        "team_name": team_name,
        "previous_record": {"wins": wins, "losses": losses},
        "was_champion": is_champion,
        "old_prestige": old_prestige,
        "new_prestige": new_prestige,
        "graduated": len(graduating),
        "returning": len(returning),
        "freshmen_added": gap,
        "roster_size": len(new_players),
    }
