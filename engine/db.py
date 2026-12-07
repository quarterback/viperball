"""
Viperball Persistence Layer
============================

SQLite-backed JSON blob store for saving and restoring session state.

Design:
  - Each "save" is a JSON document stored in a single row
  - Tables are keyed by (user_id, save_type, save_key)
  - No ORM — pure sqlite3 + json for zero-dependency operation
  - Thread-safe via WAL mode and connection-per-call pattern

Save types:
  - "pro_league"   → ProLeagueSeason state blob
  - "dq_manager"   → DraftyQueenzManager state blob
  - "college"      → College Season state blob
  - "dynasty"      → Dynasty state blob
  - "user_prefs"   → User preferences and settings
  - "league_archive" → Completed league snapshots for Champions League
"""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Any, Optional

_log = logging.getLogger("viperball.db")

# Default database location. In production the DB lives on a Fly volume so it
# survives deploys/restarts — point VIPERBALL_DB_PATH at the mount (e.g.
# /data/viperball.db). Falls back to the repo's data/ dir for local runs.
import os as _os

_DEFAULT_DB_PATH = Path(
    _os.environ.get("VIPERBALL_DB_PATH")
    or (Path(__file__).parent.parent / "data" / "viperball.db")
)

_db_path: Path = _DEFAULT_DB_PATH


def set_db_path(path: str | Path):
    """Override the database file path (e.g. for testing)."""
    global _db_path
    _db_path = Path(path)


def get_db_path() -> Path:
    return _db_path


def _connect() -> sqlite3.Connection:
    """Open a connection with WAL mode for concurrent read safety."""
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_db_path), timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist. Safe to call multiple times."""
    conn = _connect()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS saves (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT    NOT NULL DEFAULT 'default',
                save_type   TEXT    NOT NULL,
                save_key    TEXT    NOT NULL,
                label       TEXT    NOT NULL DEFAULT '',
                data        TEXT    NOT NULL,
                created_at  REAL    NOT NULL,
                updated_at  REAL    NOT NULL,
                UNIQUE(user_id, save_type, save_key)
            );

            CREATE INDEX IF NOT EXISTS idx_saves_user_type
                ON saves(user_id, save_type);

            CREATE INDEX IF NOT EXISTS idx_saves_updated
                ON saves(updated_at DESC);

            CREATE TABLE IF NOT EXISTS save_history (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT    NOT NULL DEFAULT 'default',
                save_type   TEXT    NOT NULL,
                save_key    TEXT    NOT NULL,
                label       TEXT    NOT NULL DEFAULT '',
                data        TEXT    NOT NULL,
                saved_at    REAL    NOT NULL,
                superseded_at REAL  NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_history_lookup
                ON save_history(user_id, save_type, save_key, superseded_at DESC);
        """)
        conn.commit()
        _log.info(f"Database initialized at {_db_path}")
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# CORE CRUD
# ═══════════════════════════════════════════════════════════════

# Save types that should NOT generate history (high-volume, low-value)
# Live saves are rewritten after every sim and are several MB each, so a
# history copy per write would fill the volume. The season autosave archive
# ("college_<session>") is rewritten just as often and gets the same treatment.
# A dynasty save is about 30 MB, and the live save already holds the whole
# session, so copying every dynasty save into history filled the server's
# disk within a few seasons. Dynasty saves keep no history.
# The graduate bridge (high school pipeline and graduate pools) is rewritten
# every offseason and only its newest copy is ever read.
_NO_HISTORY_TYPES = frozenset({"box_score", "season_archive_meta",
                               "college_live", "college_live_meta", "dynasty",
                               "cvl_wvl_bridge"})


def clear_heavy_history() -> int:
    """Delete history kept for save types that no longer keep any (old
    dynasty copies), and give the space back. Returns rows deleted. Safe to
    run at every start; it does nothing once the table is clean."""
    conn = _connect()
    try:
        marks = ",".join("?" * len(_NO_HISTORY_TYPES))
        n = conn.execute(f"DELETE FROM save_history WHERE save_type IN ({marks})",
                         tuple(_NO_HISTORY_TYPES)).rowcount
        conn.commit()
    finally:
        conn.close()
    if n:
        _log.info(f"Cleared {n} heavy history rows")
        try:
            conn = _connect()
            conn.execute("VACUUM")
            conn.close()
        except Exception:
            _log.warning("VACUUM after clearing history failed", exc_info=True)
    return n


def save_blob(
    save_type: str,
    save_key: str,
    data: dict,
    label: str = "",
    user_id: str = "default",
):
    """Upsert a JSON blob. Snapshots the old version to save_history before overwriting."""
    now = time.time()
    blob = json.dumps(data, default=str)
    conn = _connect()
    try:
        # Snapshot the existing row into save_history before overwriting
        # (skip for high-volume types like box scores)
        if save_type not in _NO_HISTORY_TYPES and not (
                save_type == "season_archive" and save_key.startswith("college_")
                and isinstance(data, dict) and data.get("auto")):
            conn.execute(
                """
                INSERT INTO save_history (user_id, save_type, save_key, label, data, saved_at, superseded_at)
                SELECT user_id, save_type, save_key, label, data, created_at, ?
                FROM saves
                WHERE user_id=? AND save_type=? AND save_key=?
                """,
                (now, user_id, save_type, save_key),
            )
        conn.execute(
            """
            INSERT INTO saves (user_id, save_type, save_key, label, data, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, save_type, save_key)
            DO UPDATE SET data=excluded.data, label=excluded.label, updated_at=excluded.updated_at
            """,
            (user_id, save_type, save_key, label, blob, now, now),
        )
        conn.commit()
        _log.debug(f"Saved {save_type}/{save_key} for user={user_id} ({len(blob)} bytes)")
    finally:
        conn.close()


def save_live_pair(session_id: str, payload: dict, metadata: dict,
                   label: str = "", user_id: str = "default"):
    """Commit the playable payload and its index row together.

    A full disk or interrupted transaction must leave the previous pair
    intact. Neither row generates history.
    """
    now = time.time()
    rows = [(user_id, kind, session_id, label, json.dumps(data, default=str), now, now)
            for kind, data in (("college_live", payload), ("college_live_meta", metadata))]
    conn = _connect()
    try:
        conn.executemany(
            """
            INSERT INTO saves (user_id, save_type, save_key, label, data, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, save_type, save_key)
            DO UPDATE SET data=excluded.data, label=excluded.label, updated_at=excluded.updated_at
            """, rows)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def load_blob(
    save_type: str,
    save_key: str,
    user_id: str = "default",
) -> Optional[dict]:
    """Load a JSON blob. Returns None if not found."""
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT data FROM saves WHERE user_id=? AND save_type=? AND save_key=?",
            (user_id, save_type, save_key),
        ).fetchone()
        if row is None:
            return None
        return json.loads(row["data"])
    finally:
        conn.close()


def delete_blob(
    save_type: str,
    save_key: str,
    user_id: str = "default",
):
    """Delete a saved blob."""
    conn = _connect()
    try:
        conn.execute(
            "DELETE FROM saves WHERE user_id=? AND save_type=? AND save_key=?",
            (user_id, save_type, save_key),
        )
        conn.commit()
    finally:
        conn.close()


def list_saves(
    save_type: str | None = None,
    user_id: str = "default",
) -> list[dict]:
    """List saved blobs (without loading full data). Returns metadata dicts."""
    conn = _connect()
    try:
        if save_type:
            rows = conn.execute(
                """
                SELECT save_type, save_key, label, created_at, updated_at,
                       length(data) as data_size
                FROM saves WHERE user_id=? AND save_type=?
                ORDER BY updated_at DESC
                """,
                (user_id, save_type),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT save_type, save_key, label, created_at, updated_at,
                       length(data) as data_size
                FROM saves WHERE user_id=?
                ORDER BY updated_at DESC
                """,
                (user_id,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete_all_for_user(user_id: str = "default"):
    """Delete all saves for a user."""
    conn = _connect()
    try:
        conn.execute("DELETE FROM saves WHERE user_id=?", (user_id,))
        conn.commit()
    finally:
        conn.close()


def update_save_label(
    save_type: str,
    save_key: str,
    label: str,
    user_id: str = "default",
) -> bool:
    """Rename a save (its display label). Returns True if a row was updated."""
    conn = _connect()
    try:
        cur = conn.execute(
            "UPDATE saves SET label=?, updated_at=? WHERE user_id=? AND save_type=? AND save_key=?",
            (label, time.time(), user_id, save_type, save_key),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def fork_save(
    save_type: str,
    save_key: str,
    new_key: str,
    new_label: str | None = None,
    user_id: str = "default",
) -> bool:
    """Duplicate a save's blob under a new key — branches an experiment.

    Pure row copy, so it works for any save_type without engine deserialization.
    For college saves, also clones the session's box_score rows (re-keyed to the
    new session id) so the forked league keeps its played games.
    """
    now = time.time()
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT label, data FROM saves WHERE user_id=? AND save_type=? AND save_key=?",
            (user_id, save_type, save_key),
        ).fetchone()
        if row is None:
            return False
        label = new_label if new_label is not None else f"{row['label']} (fork)"
        conn.execute(
            """
            INSERT INTO saves (user_id, save_type, save_key, label, data, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, save_type, save_key)
            DO UPDATE SET data=excluded.data, label=excluded.label, updated_at=excluded.updated_at
            """,
            (user_id, save_type, new_key, label, row["data"], now, now),
        )
        # College sessions store box scores keyed "{session_id}__w{week}__...".
        # Clone them under the new session id so the fork keeps its game history.
        if save_type == "college":
            box_rows = conn.execute(
                "SELECT save_key, label, data FROM saves "
                "WHERE user_id=? AND save_type=? AND save_key LIKE ?",
                (user_id, _BOX_SCORE_TYPE, f"{save_key}__%"),
            ).fetchall()
            for b in box_rows:
                cloned_key = b["save_key"].replace(save_key, new_key, 1)
                conn.execute(
                    """
                    INSERT INTO saves (user_id, save_type, save_key, label, data, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, save_type, save_key) DO NOTHING
                    """,
                    (user_id, _BOX_SCORE_TYPE, cloned_key, b["label"], b["data"], now, now),
                )
        conn.commit()
        return True
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# SAVE HISTORY — browse and restore previous versions
# ═══════════════════════════════════════════════════════════════

def list_save_history(
    save_type: str,
    save_key: str,
    user_id: str = "default",
    limit: int = 50,
) -> list[dict]:
    """List previous versions of a save (metadata only, newest first)."""
    conn = _connect()
    try:
        rows = conn.execute(
            """
            SELECT id, save_type, save_key, label, saved_at, superseded_at,
                   length(data) as data_size
            FROM save_history
            WHERE user_id=? AND save_type=? AND save_key=?
            ORDER BY superseded_at DESC
            LIMIT ?
            """,
            (user_id, save_type, save_key, limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def load_save_history_entry(history_id: int) -> Optional[dict]:
    """Load a specific historical save by its history row id."""
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT data FROM save_history WHERE id=?",
            (history_id,),
        ).fetchone()
        if row is None:
            return None
        return json.loads(row["data"])
    finally:
        conn.close()


def restore_save_from_history(history_id: int) -> bool:
    """Restore a historical version as the current save.

    The current save is first snapshotted to history (via save_blob),
    then replaced with the historical data.
    Returns True on success, False if history_id not found.
    """
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT user_id, save_type, save_key, label, data FROM save_history WHERE id=?",
            (history_id,),
        ).fetchone()
        if row is None:
            return False
        data = json.loads(row["data"])
    finally:
        conn.close()
    # save_blob will snapshot the current version before overwriting
    save_blob(row["save_type"], row["save_key"], data,
              label=row["label"], user_id=row["user_id"])
    _log.info(f"Restored history id={history_id} as current {row['save_type']}/{row['save_key']}")
    return True


def list_all_save_history(
    user_id: str = "default",
    save_type: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """List all historical saves for a user, optionally filtered by type."""
    conn = _connect()
    try:
        if save_type:
            rows = conn.execute(
                """
                SELECT id, save_type, save_key, label, saved_at, superseded_at,
                       length(data) as data_size
                FROM save_history
                WHERE user_id=? AND save_type=?
                ORDER BY superseded_at DESC
                LIMIT ?
                """,
                (user_id, save_type, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, save_type, save_key, label, saved_at, superseded_at,
                       length(data) as data_size
                FROM save_history
                WHERE user_id=?
                ORDER BY superseded_at DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def prune_save_history(
    keep_per_key: int = 20,
    user_id: str = "default",
):
    """Delete old history entries, keeping the most recent `keep_per_key` per (save_type, save_key).

    Prevents unbounded history growth.
    """
    conn = _connect()
    try:
        # Find distinct (save_type, save_key) combos
        combos = conn.execute(
            "SELECT DISTINCT save_type, save_key FROM save_history WHERE user_id=?",
            (user_id,),
        ).fetchall()
        total_deleted = 0
        for combo in combos:
            # Keep the newest `keep_per_key` rows, delete the rest
            deleted = conn.execute(
                """
                DELETE FROM save_history
                WHERE user_id=? AND save_type=? AND save_key=?
                  AND id NOT IN (
                    SELECT id FROM save_history
                    WHERE user_id=? AND save_type=? AND save_key=?
                    ORDER BY superseded_at DESC
                    LIMIT ?
                  )
                """,
                (user_id, combo["save_type"], combo["save_key"],
                 user_id, combo["save_type"], combo["save_key"],
                 keep_per_key),
            ).rowcount
            total_deleted += deleted
        conn.commit()
        if total_deleted:
            _log.info(f"Pruned {total_deleted} old history entries for user={user_id}")
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# CVL → WVL BRIDGE
# ═══════════════════════════════════════════════════════════════

_BRIDGE_TYPE = "cvl_wvl_bridge"


def save_graduating_pool(
    dynasty_name: str,
    player_cards: list,
    year: int,
    user_id: str = "default",
) -> str:
    """Write CVL graduates to bridge table for automatic WVL import.

    Args:
        dynasty_name: Name of the source CVL dynasty.
        player_cards: List of PlayerCard.to_dict() dicts.
        year: Dynasty calendar year the class graduated.
        user_id: User who owns the dynasty.

    Returns:
        The save_key used (for later consumption/deletion).
    """
    save_key = f"{dynasty_name}_graduates_{year}"
    save_blob(
        _BRIDGE_TYPE,
        save_key,
        {
            "source_dynasty": dynasty_name,
            "source_year": year,
            "player_count": len(player_cards),
            "players": player_cards,
            "consumed": False,
        },
        label=f"CVL graduates {dynasty_name} Y{year}",
        user_id=user_id,
    )
    _log.info(f"Bridge: published {len(player_cards)} graduates from {dynasty_name} Y{year}")
    # Keep the two newest classes per dynasty. Older pools were never
    # deleted and grew the saves file every season.
    prefix = f"{dynasty_name}_graduates_"
    for meta in list_saves(save_type=_BRIDGE_TYPE, user_id=user_id):
        key = meta["save_key"]
        if key.startswith(prefix) and key[len(prefix):].isdigit() and int(key[len(prefix):]) < year - 1:
            delete_blob(_BRIDGE_TYPE, key, user_id=user_id)
    return save_key


def load_graduating_pools(
    user_id: str = "default",
    dynasty_name: str | None = None,
    unconsumed_only: bool = True,
) -> list[dict]:
    """Read available CVL graduate pools from the bridge.

    Args:
        user_id: User who owns the dynasty.
        dynasty_name: Optional filter by source dynasty name.
        unconsumed_only: If True, only return pools not yet imported by WVL.

    Returns:
        List of dicts with keys: save_key, source_dynasty, source_year,
        player_count, players, consumed.  Sorted oldest-first.
    """
    metas = list_saves(save_type=_BRIDGE_TYPE, user_id=user_id)
    result = []
    for meta in reversed(metas):  # oldest first
        data = load_blob(_BRIDGE_TYPE, meta["save_key"], user_id=user_id)
        if data is None:
            continue
        if dynasty_name and data.get("source_dynasty") != dynasty_name:
            continue
        if unconsumed_only and data.get("consumed", False):
            continue
        data["save_key"] = meta["save_key"]
        result.append(data)
    return result


def consume_graduating_pool(
    save_key: str,
    user_id: str = "default",
) -> bool:
    """Mark a graduate pool as consumed by WVL import.

    Does NOT delete the data — it remains available for re-import if needed.
    Sets consumed=True so it won't appear in unconsumed_only queries.

    Returns True if the pool was found and marked.
    """
    data = load_blob(_BRIDGE_TYPE, save_key, user_id=user_id)
    if data is None:
        return False
    data["consumed"] = True
    save_blob(
        _BRIDGE_TYPE,
        save_key,
        data,
        label=data.get("label", ""),
        user_id=user_id,
    )
    _log.info(f"Bridge: consumed pool {save_key}")
    return True


def save_hs_pipeline(
    dynasty_name: str,
    pipeline_data: dict,
    user_id: str = "default",
) -> str:
    """Write HS recruiting pipeline to bridge for WVL preview access.

    Args:
        dynasty_name: Name of the source CVL dynasty.
        pipeline_data: HSRecruitingPipeline.to_dict() output.
        user_id: User who owns the dynasty.

    Returns:
        The save_key used.
    """
    save_key = f"{dynasty_name}_hs_pipeline"
    save_blob(
        _BRIDGE_TYPE,
        save_key,
        {
            "source_dynasty": dynasty_name,
            "type": "hs_pipeline",
            "pipeline": pipeline_data,
        },
        label=f"HS Pipeline {dynasty_name}",
        user_id=user_id,
    )
    return save_key


def load_hs_pipeline(
    user_id: str = "default",
    dynasty_name: str | None = None,
) -> dict | None:
    """Load the most recent HS pipeline data from the bridge.

    Returns the pipeline dict, or None if not found.
    """
    metas = list_saves(save_type=_BRIDGE_TYPE, user_id=user_id)
    for meta in metas:  # newest first (sorted by updated_at DESC)
        if "_hs_pipeline" not in meta["save_key"]:
            continue
        if dynasty_name and dynasty_name not in meta["save_key"]:
            continue
        data = load_blob(_BRIDGE_TYPE, meta["save_key"], user_id=user_id)
        if data and data.get("type") == "hs_pipeline":
            return data.get("pipeline")
    return None


# ═══════════════════════════════════════════════════════════════
# PRO LEAGUE SERIALIZATION
# ═══════════════════════════════════════════════════════════════

def serialize_pro_league_season(season) -> dict:
    """Serialize a ProLeagueSeason to a JSON-safe dict.

    Captures the full state needed to reconstruct the season:
    config, standings, schedule, results, player stats, playoffs.
    """
    from engine.pro_league import ProTeamRecord, Matchup

    config = season.config
    config_data = {
        "league_id": config.league_id,
        "league_name": config.league_name,
        "teams_dir": config.teams_dir,
        "divisions": config.divisions,
        "games_per_season": config.games_per_season,
        "playoff_teams": config.playoff_teams,
        "bye_count": config.bye_count,
        "calendar_start": config.calendar_start,
        "calendar_end": config.calendar_end,
        "attribute_range": list(config.attribute_range),
        "franchise_rating_range": list(config.franchise_rating_range),
        "name_pool": config.name_pool,
    }

    standings_data = {}
    for key, rec in season.standings.items():
        standings_data[key] = {
            "team_key": rec.team_key,
            "team_name": rec.team_name,
            "division": rec.division,
            "wins": rec.wins,
            "losses": rec.losses,
            "ties": rec.ties,
            "points_for": rec.points_for,
            "points_against": rec.points_against,
            "div_wins": rec.div_wins,
            "div_losses": rec.div_losses,
            "div_ties": rec.div_ties,
            "streak": rec.streak,
            "streak_type": rec.streak_type,
            "last_5": rec.last_5,
        }

    schedule_data = []
    for week_matchups in season.schedule:
        week = []
        for m in week_matchups:
            week.append({
                "home_key": m.home_key,
                "away_key": m.away_key,
                "week": m.week,
                "matchup_key": m.matchup_key,
            })
        schedule_data.append(week)

    # Results: strip the heavy "result" sub-dict (full game sim data) to
    # keep blob size manageable. We store scores, weather, names.
    results_data = {}
    for week_num, week_results in season.results.items():
        week_dict = {}
        for mk, game in week_results.items():
            week_dict[mk] = {
                "matchup_key": game["matchup_key"],
                "home_key": game["home_key"],
                "away_key": game["away_key"],
                "home_name": game["home_name"],
                "away_name": game["away_name"],
                "home_score": game["home_score"],
                "away_score": game["away_score"],
                "weather": game["weather"],
                # Include result for box scores and DQ bet resolution
                "result": _slim_game_result(game.get("result", {})),
            }
        results_data[str(week_num)] = week_dict

    playoff_data = []
    for rd in season.playoff_bracket:
        matchups = []
        for m in rd["matchups"]:
            m_data = {
                "home": m["home"],
                "away": m["away"],
                "round": m["round"],
            }
            if m["result"]:
                m_data["result"] = {
                    "home_score": m["result"]["home_score"],
                    "away_score": m["result"]["away_score"],
                    "winner": m["result"]["winner"],
                    "winner_name": m["result"]["winner_name"],
                }
            else:
                m_data["result"] = None
            matchups.append(m_data)
        playoff_data.append({
            "round_name": rd["round_name"],
            "matchups": matchups,
            "bye_teams": rd.get("bye_teams", []),
            "completed": rd["completed"],
        })

    return {
        "version": 1,
        "config": config_data,
        "standings": standings_data,
        "schedule": schedule_data,
        "results": results_data,
        "player_season_stats": season.player_season_stats,
        "current_week": season.current_week,
        "total_weeks": season.total_weeks,
        "phase": season.phase,
        "playoff_bracket": playoff_data,
        "playoff_round": season.playoff_round,
        "champion": season.champion,
    }


def _slim_game_result(result: dict) -> dict:
    """Strip a full game result to just scores, stats, and player stats.

    Removes play-by-play, drive logs, narrative text — keeps what's needed
    for box scores and DQ resolution.
    """
    if not result:
        return {}
    slim = {}
    if "final_score" in result:
        slim["final_score"] = result["final_score"]
    if "stats" in result:
        slim["stats"] = result["stats"]
    if "player_stats" in result:
        slim["player_stats"] = result["player_stats"]
    return slim


def deserialize_pro_league_season(data: dict):
    """Reconstruct a ProLeagueSeason from a serialized dict."""
    from engine.pro_league import (
        ProLeagueSeason, ProLeagueConfig, ProTeamRecord, Matchup,
    )
    from engine.game_engine import load_team_from_json
    from pathlib import Path as _Path

    cfg_data = data["config"]
    config = ProLeagueConfig(
        league_id=cfg_data["league_id"],
        league_name=cfg_data["league_name"],
        teams_dir=cfg_data["teams_dir"],
        divisions=cfg_data["divisions"],
        games_per_season=cfg_data["games_per_season"],
        playoff_teams=cfg_data["playoff_teams"],
        bye_count=cfg_data["bye_count"],
        calendar_start=cfg_data["calendar_start"],
        calendar_end=cfg_data["calendar_end"],
        attribute_range=tuple(cfg_data["attribute_range"]),
        franchise_rating_range=tuple(cfg_data["franchise_rating_range"]),
        name_pool=cfg_data.get("name_pool", "male_english"),
    )

    # Build without __init__ to avoid re-loading teams and regenerating schedule
    season = ProLeagueSeason.__new__(ProLeagueSeason)
    season.config = config

    # Reload teams from JSON files (teams are stateless configs, always fresh from disk)
    season.teams = {}
    if config.teams_dir:
        from engine.pro_league import DATA_DIR
        teams_path = DATA_DIR.parent / config.teams_dir
        for div_name, team_keys in config.divisions.items():
            for key in team_keys:
                filepath = teams_path / f"{key}.json"
                if filepath.exists():
                    season.teams[key] = load_team_from_json(str(filepath))

    # Restore standings
    season.standings = {}
    for key, rec_data in data["standings"].items():
        rec = ProTeamRecord(
            team_key=rec_data["team_key"],
            team_name=rec_data["team_name"],
            division=rec_data["division"],
            wins=rec_data["wins"],
            losses=rec_data["losses"],
            ties=rec_data.get("ties", 0),
            points_for=rec_data["points_for"],
            points_against=rec_data["points_against"],
            div_wins=rec_data["div_wins"],
            div_losses=rec_data["div_losses"],
            div_ties=rec_data.get("div_ties", 0),
            streak=rec_data["streak"],
            streak_type=rec_data["streak_type"],
            last_5=rec_data["last_5"],
        )
        season.standings[key] = rec

    # Restore schedule
    season.schedule = []
    for week_data in data["schedule"]:
        week = []
        for m_data in week_data:
            week.append(Matchup(
                home_key=m_data["home_key"],
                away_key=m_data["away_key"],
                week=m_data["week"],
                matchup_key=m_data["matchup_key"],
            ))
        season.schedule.append(week)

    # Restore results (convert string keys back to ints)
    season.results = {}
    for week_str, week_results in data.get("results", {}).items():
        season.results[int(week_str)] = week_results

    season.player_season_stats = data.get("player_season_stats", {})
    season.current_week = data["current_week"]
    season.total_weeks = data["total_weeks"]
    season.phase = data["phase"]
    season.playoff_round = data.get("playoff_round", 0)
    season.champion = data.get("champion")

    # Restore playoff bracket
    season.playoff_bracket = data.get("playoff_bracket", [])

    return season


# ═══════════════════════════════════════════════════════════════
# DRAFTYQUEENZ SERIALIZATION
# ═══════════════════════════════════════════════════════════════

def serialize_dq_manager(dq) -> dict:
    """Serialize a DraftyQueenzManager to a JSON-safe dict."""
    from engine.draftyqueenz import Pick, Parlay, WeeklyContest

    contests_data = {}
    for week, contest in dq.weekly_contests.items():
        picks = []
        for p in contest.picks:
            picks.append({
                "pick_type": p.pick_type,
                "game_home": p.game_home,
                "game_away": p.game_away,
                "selection": p.selection,
                "amount": p.amount,
                "odds_snapshot": p.odds_snapshot,
                "payout": p.payout,
                "result": p.result,
            })
        parlays = []
        for pl in contest.parlays:
            legs = [{
                "pick_type": leg.pick_type,
                "game_home": leg.game_home,
                "game_away": leg.game_away,
                "selection": leg.selection,
                "amount": leg.amount,
                "odds_snapshot": leg.odds_snapshot,
                "payout": leg.payout,
                "result": leg.result,
            } for leg in pl.legs]
            parlays.append({
                "legs": legs,
                "amount": pl.amount,
                "multiplier": pl.multiplier,
                "payout": pl.payout,
                "result": pl.result,
            })

        odds_data = []
        for o in contest.odds:
            odds_data.append(o.to_dict())

        contests_data[str(week)] = {
            "week": contest.week,
            "picks": picks,
            "parlays": parlays,
            "odds": odds_data,
            "resolved": contest.resolved,
            "jackpot_bonus": contest.jackpot_bonus,
        }

    donations_data = [d.to_dict() for d in dq.donations]

    return {
        "version": 1,
        "manager_name": dq.manager_name,
        "bankroll": dq.bankroll.to_dict(),
        "weekly_contests": contests_data,
        "donations": donations_data,
        "season_year": dq.season_year,
        "total_picks_made": dq.total_picks_made,
        "total_picks_won": dq.total_picks_won,
        "total_parlays_made": dq.total_parlays_made,
        "total_parlays_won": dq.total_parlays_won,
        "total_fantasy_entries": dq.total_fantasy_entries,
        "total_fantasy_top3": dq.total_fantasy_top3,
        "total_jackpots": dq.total_jackpots,
        "career_donated": dq.career_donated,
        "peak_bankroll": dq.peak_bankroll,
    }


def deserialize_dq_manager(data: dict):
    """Reconstruct a DraftyQueenzManager from a serialized dict."""
    from engine.draftyqueenz import (
        DraftyQueenzManager, Bankroll, WeeklyContest, Pick, Parlay,
        GameOdds, BoosterDonation, STARTING_BANKROLL,
    )

    dq = DraftyQueenzManager.__new__(DraftyQueenzManager)
    dq.manager_name = data.get("manager_name", "Coach")

    # Restore bankroll
    br_data = data.get("bankroll", {})
    dq.bankroll = Bankroll(
        balance=br_data.get("balance", STARTING_BANKROLL),
        history=br_data.get("history", []),
    )

    # Restore weekly contests
    dq.weekly_contests = {}
    for week_str, c_data in data.get("weekly_contests", {}).items():
        contest = WeeklyContest(week=c_data["week"])

        # Restore picks
        contest.picks = []
        for p_data in c_data.get("picks", []):
            contest.picks.append(Pick(
                pick_type=p_data["pick_type"],
                game_home=p_data["game_home"],
                game_away=p_data["game_away"],
                selection=p_data["selection"],
                amount=p_data["amount"],
                odds_snapshot=p_data.get("odds_snapshot", {}),
                payout=p_data.get("payout", 0.0),
                result=p_data.get("result", ""),
            ))

        # Restore parlays
        contest.parlays = []
        for pl_data in c_data.get("parlays", []):
            legs = [Pick(
                pick_type=leg["pick_type"],
                game_home=leg["game_home"],
                game_away=leg["game_away"],
                selection=leg["selection"],
                amount=leg["amount"],
                odds_snapshot=leg.get("odds_snapshot", {}),
                payout=leg.get("payout", 0.0),
                result=leg.get("result", ""),
            ) for leg in pl_data.get("legs", [])]
            contest.parlays.append(Parlay(
                legs=legs,
                amount=pl_data["amount"],
                multiplier=pl_data["multiplier"],
                payout=pl_data.get("payout", 0.0),
                result=pl_data.get("result", ""),
            ))

        # Restore odds
        contest.odds = []
        for o_data in c_data.get("odds", []):
            contest.odds.append(GameOdds(
                home_team=o_data["home_team"],
                away_team=o_data["away_team"],
                home_win_prob=o_data["home_win_prob"],
                spread=o_data["spread"],
                over_under=o_data["over_under"],
                home_moneyline=o_data["home_moneyline"],
                away_moneyline=o_data["away_moneyline"],
                chaos_ou=o_data.get("chaos_ou", 40.0),
                kick_pass_ou=o_data.get("kick_pass_ou", 14.5),
            ))

        contest.resolved = c_data.get("resolved", False)
        contest.jackpot_bonus = c_data.get("jackpot_bonus", 0)

        # Restore remaining contest fields with safe defaults
        contest.player_pool = []
        contest.ai_rosters = []
        contest.user_roster = None

        dq.weekly_contests[int(week_str)] = contest

    # Restore donations
    dq.donations = []
    for d_data in data.get("donations", []):
        dq.donations.append(BoosterDonation(
            donation_type=d_data.get("type", d_data.get("donation_type", "")),
            amount=d_data.get("amount", 0),
            boost_value=d_data.get("boost_value", 0.0),
            week=d_data.get("week", 0),
            target_team=d_data.get("target_team", ""),
        ))

    # Restore cumulative stats
    dq.season_year = data.get("season_year", 1)
    dq.total_picks_made = data.get("total_picks_made", 0)
    dq.total_picks_won = data.get("total_picks_won", 0)
    dq.total_parlays_made = data.get("total_parlays_made", 0)
    dq.total_parlays_won = data.get("total_parlays_won", 0)
    dq.total_fantasy_entries = data.get("total_fantasy_entries", 0)
    dq.total_fantasy_top3 = data.get("total_fantasy_top3", 0)
    dq.total_jackpots = data.get("total_jackpots", 0)
    dq.career_donated = data.get("career_donated", 0)
    dq.peak_bankroll = data.get("peak_bankroll", STARTING_BANKROLL)

    return dq


# ═══════════════════════════════════════════════════════════════
# HIGH-LEVEL SAVE/LOAD FOR PRO LEAGUES
# ═══════════════════════════════════════════════════════════════

def save_pro_league(league_id: str, session_id: str, season, dq_manager,
                    user_id: str = "default"):
    """Save a pro league season and its DQ manager to the database."""
    season_data = serialize_pro_league_season(season)
    save_blob("pro_league", f"{league_id}_{session_id}", season_data,
              label=season.config.league_name, user_id=user_id)

    dq_data = serialize_dq_manager(dq_manager)
    save_blob("dq_manager", f"{league_id}_{session_id}", dq_data,
              label=f"{season.config.league_name} DQ", user_id=user_id)

    _log.info(f"Saved pro league {league_id} (session={session_id}) for user={user_id}")


def load_pro_league(league_id: str, session_id: str,
                    user_id: str = "default") -> tuple:
    """Load a pro league season and DQ manager. Returns (season, dq_manager) or (None, None)."""
    season_data = load_blob("pro_league", f"{league_id}_{session_id}", user_id=user_id)
    if season_data is None:
        return None, None

    season = deserialize_pro_league_season(season_data)

    dq_data = load_blob("dq_manager", f"{league_id}_{session_id}", user_id=user_id)
    if dq_data:
        dq_manager = deserialize_dq_manager(dq_data)
    else:
        from engine.draftyqueenz import DraftyQueenzManager
        dq_manager = DraftyQueenzManager(manager_name=f"{season.config.league_name} Bettor")

    return season, dq_manager


def list_pro_league_saves(user_id: str = "default") -> list[dict]:
    """List all saved pro league sessions for a user."""
    return list_saves("pro_league", user_id=user_id)


def delete_pro_league_save(league_id: str, session_id: str,
                           user_id: str = "default"):
    """Delete a saved pro league session and its DQ manager."""
    key = f"{league_id}_{session_id}"
    delete_blob("pro_league", key, user_id=user_id)
    delete_blob("dq_manager", key, user_id=user_id)


# ═══════════════════════════════════════════════════════════════
# LEAGUE ARCHIVE (for Champions League qualifiers)
# ═══════════════════════════════════════════════════════════════

def save_league_archive(league_id: str, snapshot: dict, user_id: str = "default"):
    """Save a completed league's champion/qualifier data for Champions League."""
    save_blob("league_archive", league_id, snapshot,
              label=snapshot.get("league_name", league_id), user_id=user_id)


def load_all_league_archives(user_id: str = "default") -> dict[str, dict]:
    """Load all league archives for Champions League qualification."""
    saves = list_saves("league_archive", user_id=user_id)
    archives = {}
    for save_info in saves:
        data = load_blob("league_archive", save_info["save_key"], user_id=user_id)
        if data:
            archives[save_info["save_key"]] = data
    return archives


# ═══════════════════════════════════════════════════════════════
# SEASON ARCHIVE (persisted snapshots of completed seasons)
# ═══════════════════════════════════════════════════════════════

def save_season_archive(archive_key: str, snapshot: dict, user_id: str = "default"):
    """Save a completed season snapshot (college or FIV) to the database.

    Also saves a lightweight summary blob (season_archive_meta) so the
    archive index page can display champion / team-count / games-played
    without loading the full 50+ MB snapshot.
    """
    save_blob("season_archive", archive_key, snapshot,
              label=snapshot.get("label", archive_key), user_id=user_id)
    # Save lightweight summary for fast listing
    meta = {
        "type": snapshot.get("type", "college"),
        "label": snapshot.get("label", archive_key),
        "champion": snapshot.get("champion"),
        "team_count": snapshot.get("team_count", 0),
        "games_played": snapshot.get("games_played", 0),
        "total_games": snapshot.get("total_games", 0),
    }
    save_blob("season_archive_meta", archive_key, meta,
              label=snapshot.get("label", archive_key), user_id=user_id)
    _log.info(f"Saved season archive '{archive_key}' for user={user_id}")


def load_season_archive(archive_key: str, user_id: str = "default") -> Optional[dict]:
    """Load a season archive snapshot."""
    return load_blob("season_archive", archive_key, user_id=user_id)


def load_season_archive_meta(archive_key: str, user_id: str = "default") -> Optional[dict]:
    """Load lightweight archive summary (champion, team_count, etc.)."""
    return load_blob("season_archive_meta", archive_key, user_id=user_id)


def list_season_archives(user_id: str = "default") -> list[dict]:
    """List all season archives (metadata only, no full data)."""
    return list_saves("season_archive", user_id=user_id)


def delete_season_archive(archive_key: str, user_id: str = "default"):
    """Delete a season archive."""
    delete_blob("season_archive", archive_key, user_id=user_id)
    delete_blob("season_archive_meta", archive_key, user_id=user_id)


# ═══════════════════════════════════════════════════════════════
# WVL MULTI-TIER SEASON SERIALIZATION
# ═══════════════════════════════════════════════════════════════

def serialize_wvl_season(wvl_season) -> dict:
    """Serialize a WVLMultiTierSeason to a JSON-safe dict.

    Reuses serialize_pro_league_season for each tier's ProLeagueSeason,
    plus WVL-specific fields (tier_assignments, phase, promotion_result).
    """
    tier_data = {}
    for tier_num, season in wvl_season.tier_seasons.items():
        tier_data[str(tier_num)] = serialize_pro_league_season(season)
        # Also serialize the injury tracker if present
        if getattr(season, 'injury_tracker', None) is not None:
            tracker = season.injury_tracker
            tier_data[str(tier_num)]["injury_tracker"] = _serialize_injury_tracker(tracker)

    result = {
        "version": 1,
        "tier_assignments": {k: v for k, v in wvl_season.tier_assignments.items()},
        "tier_seasons": tier_data,
        "phase": wvl_season.phase,
        "current_week": wvl_season.current_week,
    }

    if wvl_season.promotion_result is not None:
        result["promotion_result"] = wvl_season.promotion_result.to_dict()

    return result


def _serialize_injury_tracker(tracker) -> dict:
    """Serialize an InjuryTracker to a JSON-safe dict."""
    active = {}
    for team_name, injuries in tracker.active_injuries.items():
        active[team_name] = [inj.to_dict() for inj in injuries]
    season_log = [inj.to_dict() for inj in tracker.season_log]
    return {"active_injuries": active, "season_log": season_log,
            "team_injury_mult": dict(getattr(tracker, "team_injury_mult", None) or {}),
            "team_recovery_mult": dict(getattr(tracker, "team_recovery_mult", None) or {})}


def _deserialize_injury_tracker(data: dict):
    """Reconstruct an InjuryTracker from a serialized dict."""
    from engine.injuries import InjuryTracker, Injury
    import random

    tracker = InjuryTracker()
    tracker.rng = random.Random()
    tracker.team_injury_mult = dict(data.get("team_injury_mult") or {})
    tracker.team_recovery_mult = dict(data.get("team_recovery_mult") or {})

    for team_name, inj_list in data.get("active_injuries", {}).items():
        tracker.active_injuries[team_name] = [
            Injury(**{k: v for k, v in d.items() if k in Injury.__dataclass_fields__})
            for d in inj_list
        ]
    tracker.season_log = [
        Injury(**{k: v for k, v in d.items() if k in Injury.__dataclass_fields__})
        for d in data.get("season_log", [])
    ]
    return tracker


def deserialize_wvl_season(data: dict):
    """Reconstruct a WVLMultiTierSeason from a serialized dict."""
    from engine.wvl_season import WVLMultiTierSeason
    from engine.promotion_relegation import (
        PromotionRelegationResult, TierMovement, PromotionPlayoff,
    )

    # Build without __init__ to avoid re-loading all teams
    wvl = WVLMultiTierSeason.__new__(WVLMultiTierSeason)
    wvl.tier_assignments = data["tier_assignments"]
    wvl.phase = data.get("phase", "regular_season")
    wvl.current_week = data.get("current_week", 0)

    # Deserialize each tier's ProLeagueSeason
    wvl.tier_seasons = {}
    for tier_str, season_data in data.get("tier_seasons", {}).items():
        tier_num = int(tier_str)
        season = deserialize_pro_league_season(season_data)

        # Restore injury tracker if present
        if "injury_tracker" in season_data:
            season.injury_tracker = _deserialize_injury_tracker(season_data["injury_tracker"])
        else:
            season.injury_tracker = None

        # For WVL tiers, teams may span multiple directories. If deserialization
        # didn't find all teams (teams_dir only covers one tier), scan all dirs.
        if not season.teams:
            from engine.wvl_config import ALL_WVL_TIERS
            from engine.game_engine import load_team_from_json
            from engine.wvl_season import DATA_DIR
            all_wvl_teams = {}
            for tc in ALL_WVL_TIERS:
                td = DATA_DIR.parent / tc.teams_dir
                if td.exists():
                    for f in sorted(td.glob("*.json")):
                        key = f.stem
                        if key not in all_wvl_teams:
                            try:
                                all_wvl_teams[key] = load_team_from_json(str(f))
                            except Exception:
                                pass
            for div_keys in season.config.divisions.values():
                for key in div_keys:
                    if key in all_wvl_teams:
                        season.teams[key] = all_wvl_teams[key]

        wvl.tier_seasons[tier_num] = season

    # Restore promotion result if present
    prom_data = data.get("promotion_result")
    if prom_data:
        movements = [
            TierMovement(
                team_key=m["team_key"],
                team_name=m["team_name"],
                from_tier=m["from_tier"],
                to_tier=m["to_tier"],
                reason=m["reason"],
            )
            for m in prom_data.get("movements", [])
        ]
        playoffs = [
            PromotionPlayoff(
                higher_tier=p["higher_tier"],
                higher_tier_team_key=p.get("higher_tier_team", ""),
                higher_tier_team_name=p.get("higher_tier_team_name", ""),
                lower_tier_team_key=p.get("lower_tier_team", ""),
                lower_tier_team_name=p.get("lower_tier_team_name", ""),
                winner_key=p.get("winner"),
                winner_name=p.get("winner_name"),
                score=p.get("score"),
            )
            for p in prom_data.get("playoffs", [])
        ]
        wvl.promotion_result = PromotionRelegationResult(
            movements=movements,
            playoffs=playoffs,
            new_tier_assignments=prom_data.get("new_tier_assignments", {}),
        )
    else:
        wvl.promotion_result = None

    return wvl


# ═══════════════════════════════════════════════════════════════
# HIGH-LEVEL SAVE/LOAD FOR WVL
# ═══════════════════════════════════════════════════════════════

def save_wvl_season(wvl_season, user_id: str = "default"):
    """Save a WVL multi-tier season to the database."""
    data = serialize_wvl_season(wvl_season)
    save_blob("wvl_season", "current", data, label="WVL Season", user_id=user_id)
    _log.info(f"Saved WVL season for user={user_id}")


def load_wvl_season(user_id: str = "default"):
    """Load a WVL multi-tier season. Returns the season or None."""
    data = load_blob("wvl_season", "current", user_id=user_id)
    if data is None:
        return None
    try:
        return deserialize_wvl_season(data)
    except Exception as e:
        _log.warning(f"Failed to deserialize WVL season: {e}")
        return None


def delete_wvl_season(user_id: str = "default"):
    """Delete a saved WVL season."""
    delete_blob("wvl_season", "current", user_id=user_id)


# ═══════════════════════════════════════════════════════════════
# DYNASTY SERIALIZATION
# ═══════════════════════════════════════════════════════════════

def serialize_dynasty(dynasty) -> dict:
    """Serialize a Dynasty to a JSON-safe dict for database storage.

    Follows the same pattern as Dynasty.save() but captures additional
    fields (prestige, histories, rivalries) that the file-based save skips.
    Does NOT serialize Season objects (too large) — only metadata/summaries.
    """
    from dataclasses import asdict

    data = {
        "dynasty_name": dynasty.dynasty_name,
        "coach": asdict(dynasty.coach),
        "current_year": dynasty.current_year,
        "conferences": {name: asdict(conf) for name, conf in dynasty.conferences.items()},
        "team_histories": {name: asdict(h) for name, h in dynasty.team_histories.items()},
        "awards_history": {str(year): asdict(a) for year, a in dynasty.awards_history.items()},
        "record_book": asdict(dynasty.record_book),
        "team_prestige": dict(dynasty.team_prestige) if dynasty.team_prestige else {},
        "games_per_team": dynasty.games_per_team,
        "playoff_size": dynasty.playoff_size,
        "bowl_count": dynasty.bowl_count,
        "rivalries": dynasty.rivalries if dynasty.rivalries else {},
        "rivalry_ledger": dynasty.rivalry_ledger if dynasty.rivalry_ledger else {},
        "player_stats": {
            name: asdict(ps) for name, ps in dynasty.player_stats.items()
        } if dynasty.player_stats else {},
        "honors_history": {str(k): v for k, v in dynasty.honors_history.items()} if dynasty.honors_history else {},
        "injury_history": {str(k): v for k, v in dynasty.injury_history.items()} if dynasty.injury_history else {},
        "development_history": {str(k): v for k, v in dynasty.development_history.items()} if dynasty.development_history else {},
        "recruiting_history": {str(k): v for k, v in dynasty.recruiting_history.items()} if dynasty.recruiting_history else {},
        "portal_history": {str(k): v for k, v in dynasty.portal_history.items()} if dynasty.portal_history else {},
        "nil_history": {str(k): v for k, v in dynasty.nil_history.items()} if dynasty.nil_history else {},
        "coaching_history": {str(k): v for k, v in dynasty.coaching_history.items()} if dynasty.coaching_history else {},
        # NIL economy and front office (engine/nil_economy.py); plain JSON.
        "nil_state": getattr(dynasty, "nil_state", None) or {},
    }

    # Coaching staffs — CoachCard objects need .to_dict()
    if dynasty._coaching_staffs:
        try:
            from engine.coaching import CoachCard
            staffs = {}
            for team_name, staff in dynasty._coaching_staffs.items():
                staffs[team_name] = {
                    role: (card.to_dict() if isinstance(card, CoachCard) else card)
                    for role, card in staff.items()
                }
            data["coaching_staffs"] = staffs
        except Exception:
            data["coaching_staffs"] = {}
    else:
        data["coaching_staffs"] = {}

    # Preserve learned coordinator and package familiarity in real app saves.
    data["playbook_assignments"] = dynasty.playbook_assignments
    data["pending_computer_books"] = dynasty.pending_computer_books
    data["bonus_possessions"] = bool(getattr(dynasty, "bonus_possessions", False))
    data["team_installations"] = dict(getattr(dynasty, "_team_installations", {}) or {})

    # Preserve prospective recruits and their development across reloads.
    pipeline = getattr(dynasty, "_hs_pipeline", None)
    if pipeline is not None:
        data["hs_pipeline_state"] = pipeline.save_state()
    hs_league = getattr(dynasty, "_hs_league", None)
    if hs_league is not None:
        import base64, zlib
        # The full national high-school league is much larger than a
        # recruiting shortlist. Compress it inside the versioned save.
        state = json.dumps(hs_league.save_state(), separators=(",",":")).encode()
        data["hs_league_state"] = {"codec":"zlib-json-v1",
            "data":base64.b64encode(zlib.compress(state, 3)).decode("ascii")}
    last_pool = getattr(dynasty,"_last_recruit_pool",None)
    if last_pool:
        data["last_recruit_pool"] = [asdict(r) for r in last_pool]

    # Next-season rosters (persisted by offseason_complete for roster continuity)
    next_rosters = getattr(dynasty, '_next_season_rosters', None)
    if next_rosters:
        data["next_season_rosters"] = next_rosters

    # Program registry: custom (added) programs + retired (frozen) program names.
    data["custom_programs"] = list(getattr(dynasty, "custom_programs", []) or [])
    data["retired_programs"] = list(getattr(dynasty, "retired_programs", []) or [])
    data["pending_retired_dispersal"] = list(dynasty._pending_retired_dispersal)
    # A conference map saved in the offseason, applied when the next season starts.
    data["pending_alignment"] = getattr(dynasty, "pending_alignment", None)
    data["nationality_mix"] = getattr(dynasty, "nationality_mix", None)

    # Career tracker (alumni / hall-of-fame data)
    tracker = getattr(dynasty, 'career_tracker', None)
    if tracker and tracker.careers:
        data["career_tracker"] = {
            k: v.to_dict() for k, v in tracker.careers.items()
        }

    return data


def deserialize_dynasty(data: dict):
    """Reconstruct a Dynasty from a serialized dict."""
    from engine.dynasty import Dynasty, Coach, Conference, TeamHistory, SeasonAwards, RecordBook, PlayerCareerStats

    dynasty = Dynasty(
        dynasty_name=data["dynasty_name"],
        coach=Coach(**data["coach"]),
        current_year=data["current_year"],
    )

    # Conferences
    for name, conf_data in data.get("conferences", {}).items():
        dynasty.conferences[name] = Conference(**conf_data)

    # Team histories
    for name, h_data in data.get("team_histories", {}).items():
        # Convert string year keys back to int in season_records
        if "season_records" in h_data:
            h_data["season_records"] = {int(k): v for k, v in h_data["season_records"].items()}
        dynasty.team_histories[name] = TeamHistory(**h_data)

    # Awards history
    for year_str, a_data in data.get("awards_history", {}).items():
        dynasty.awards_history[int(year_str)] = SeasonAwards(**a_data)

    # Record book
    if "record_book" in data:
        dynasty.record_book = RecordBook(**data["record_book"])

    # Simple dict fields
    dynasty.team_prestige = data.get("team_prestige", {})
    dynasty.games_per_team = data.get("games_per_team", 12)
    dynasty.playoff_size = data.get("playoff_size", 8)
    dynasty.bowl_count = data.get("bowl_count", 4)
    dynasty.rivalries = data.get("rivalries", {})
    dynasty.rivalry_ledger = data.get("rivalry_ledger", {})

    # Int-keyed history dicts
    dynasty.honors_history = {int(k): v for k, v in data.get("honors_history", {}).items()}
    dynasty.injury_history = {int(k): v for k, v in data.get("injury_history", {}).items()}
    dynasty.development_history = {int(k) if str(k).isdigit() else k: v
                                   for k, v in data.get("development_history", {}).items()}
    dynasty.recruiting_history = {int(k): v for k, v in data.get("recruiting_history", {}).items()}
    dynasty.portal_history = {int(k): v for k, v in data.get("portal_history", {}).items()}
    dynasty.nil_history = {int(k): v for k, v in data.get("nil_history", {}).items()}
    dynasty.coaching_history = {int(k): v for k, v in data.get("coaching_history", {}).items()}
    dynasty.nil_state = data.get("nil_state") or {}

    # Player career stats
    for name, ps_data in data.get("player_stats", {}).items():
        dynasty.player_stats[name] = PlayerCareerStats(**ps_data)

    # Coaching staffs
    if data.get("coaching_staffs"):
        try:
            from engine.coaching import CoachCard
            for team_name, staff_data in data["coaching_staffs"].items():
                dynasty._coaching_staffs[team_name] = {
                    role: CoachCard.from_dict(card_data)
                    for role, card_data in staff_data.items()
                }
        except Exception:
            pass

    # Coach season_records int keys
    if dynasty.coach.season_records:
        dynasty.coach.season_records = {int(k): v for k, v in dynasty.coach.season_records.items()}

    # Conference championship_history int keys
    for conf in dynasty.conferences.values():
        if conf.championship_history:
            conf.championship_history = {int(k): v for k, v in conf.championship_history.items()}

    from engine.team_installation import ensure_installation
    dynasty.playbook_assignments = data.get("playbook_assignments") or {}
    dynasty.pending_computer_books = data.get("pending_computer_books") or []
    dynasty.bonus_possessions = bool(data.get("bonus_possessions", False))
    dynasty._team_installations = {
        name: ensure_installation(rec, name)
        for name, rec in (data.get("team_installations") or {}).items() if rec
    }

    if data.get("hs_pipeline_state") is not None:
        from engine.recruiting import HSRecruitingPipeline
        dynasty._hs_pipeline = HSRecruitingPipeline.from_save_state(data["hs_pipeline_state"])
    if data.get("hs_league_state") is not None:
        from engine.hs_league import HSLeague
        state = data["hs_league_state"]
        if state.get("codec") == "zlib-json-v1":
            import base64, zlib
            state = json.loads(zlib.decompress(base64.b64decode(state["data"])))
        dynasty._hs_league = HSLeague.from_save_state(state)
    if data.get("last_recruit_pool") is not None:
        from engine.recruiting import Recruit
        dynasty._last_recruit_pool = [Recruit(**r) for r in data["last_recruit_pool"]]

    # Next-season rosters (roster continuity across seasons)
    next_rosters = data.get("next_season_rosters")
    if next_rosters:
        dynasty._next_season_rosters = next_rosters

    dynasty.custom_programs = list(data.get("custom_programs", []) or [])
    dynasty.retired_programs = list(data.get("retired_programs", []) or [])
    dynasty._pending_retired_dispersal = list(data.get("pending_retired_dispersal", []) or [])
    dynasty.pending_alignment = data.get("pending_alignment") or None
    dynasty.nationality_mix = data.get("nationality_mix") or None

    # Career tracker (alumni / hall-of-fame data)
    if data.get("career_tracker"):
        from engine.player_career_tracker import PlayerCareerTracker, PlayerCareerRecord
        tracker = PlayerCareerTracker()
        for key, record_data in data["career_tracker"].items():
            tracker.careers[key] = PlayerCareerRecord.from_dict(record_data)
        dynasty.career_tracker = tracker

    return dynasty


# ═══════════════════════════════════════════════════════════════
# HIGH-LEVEL SAVE/LOAD FOR DYNASTY
# ═══════════════════════════════════════════════════════════════

def _dynasty_summary(data: dict) -> dict:
    """The few fields the dynasty list reads, kept outside the compressed
    copy so listing never has to open it."""
    coach = data.get("coach") or {}
    return {
        "dynasty_name": data.get("dynasty_name", ""),
        "current_year": data.get("current_year", 0),
        "seasons_played": len(coach.get("season_records") or {}),
        "coach": {"name": coach.get("name", ""),
                  "team_name": coach.get("team_name", coach.get("team", ""))},
    }


def _pack_dynasty(data: dict) -> dict:
    """A dynasty copy is about 50 MB of JSON at 344 programs. Stored gzip
    compressed (about a fifth of that) with its list fields alongside."""
    import base64
    import gzip
    raw = json.dumps(data, default=str).encode("utf-8")
    return {"packed": 1, **_dynasty_summary(data),
            "gz": base64.b64encode(gzip.compress(raw, 6)).decode("ascii")}


def _unpack_dynasty(row: dict) -> dict:
    if not isinstance(row, dict) or "gz" not in row:
        return row  # an older, uncompressed copy
    import base64
    import gzip
    return json.loads(gzip.decompress(base64.b64decode(row["gz"])).decode("utf-8"))


def save_dynasty(dynasty, save_key: str = "current", user_id: str = "default"):
    """Save a dynasty to the database. A failure is logged, never raised:
    the live save (engine/live_saves.py) holds the whole session, and a
    failed copy here must not stop the game."""
    try:
        data = serialize_dynasty(dynasty)
        save_blob("dynasty", save_key, _pack_dynasty(data),
                  label=dynasty.dynasty_name, user_id=user_id)
        _log.info(f"Saved dynasty '{dynasty.dynasty_name}' (key={save_key}) for user={user_id}")
    except Exception:
        _log.warning(f"Saving dynasty '{getattr(dynasty, 'dynasty_name', '')}' (key={save_key}) failed",
                     exc_info=True)


def load_dynasty(save_key: str = "current", user_id: str = "default"):
    """Load a dynasty from the database. Returns the Dynasty or None."""
    row = load_blob("dynasty", save_key, user_id=user_id)
    if row is None:
        return None
    try:
        return deserialize_dynasty(_unpack_dynasty(row))
    except Exception as e:
        _log.warning(f"Failed to deserialize dynasty: {e}")
        return None


_CLEAR_MARK = ("maintenance", "clear_saved_games_2026_12_05")
# Game data cleared by the one time cleanup. Saved playbooks ("playbook") are
# the player's own library, not old games, so they stay.
_CLEAR_KEEP = ("playbook", "maintenance")


def clear_saved_games_once() -> int:
    """One time cleanup the owner asked for on 2026-12-05, when no game on
    the server was in use: delete every saved game and everything stored
    with one (live saves, dynasty copies, game results, archives, league and
    career saves, hall of fame, notes) and all save history, then give the
    space back. Saved playbooks stay. A marker row keeps this from running
    again. Returns rows deleted."""
    if load_blob(*_CLEAR_MARK) is not None:
        return 0
    marks = ",".join("?" * len(_CLEAR_KEEP))
    conn = _connect()
    try:
        n = conn.execute(f"DELETE FROM saves WHERE save_type NOT IN ({marks})", _CLEAR_KEEP).rowcount
        conn.execute(f"DELETE FROM save_history WHERE save_type NOT IN ({marks})", _CLEAR_KEEP)
        conn.commit()
    finally:
        conn.close()
    _log.info(f"Cleared {n} saved game rows")
    try:
        conn = _connect()
        conn.execute("VACUUM")
        conn.close()
    except Exception:
        _log.warning("VACUUM after clearing saved games failed", exc_info=True)
    save_blob(*_CLEAR_MARK, {"deleted": n, "at": time.time()})
    return n


def compress_dynasty_copies(user_id: str = "default") -> int:
    """Rewrite older uncompressed dynasty copies in the compressed form, one
    at a time, so a full disk gets space back. Returns rows rewritten."""
    conn = _connect()
    try:
        keys = [r[0] for r in conn.execute(
            "SELECT save_key FROM saves WHERE user_id=? AND save_type='dynasty' "
            "AND substr(data, 1, 12) != ?", (user_id, '{"packed": 1')).fetchall()]
    finally:
        conn.close()
    done = 0
    for key in keys:
        try:
            row = load_blob("dynasty", key, user_id=user_id)
            if not isinstance(row, dict) or "gz" in row:
                continue
            packed = _pack_dynasty(row)
            conn = _connect()
            try:
                conn.execute("UPDATE saves SET data=? WHERE user_id=? AND save_type='dynasty' AND save_key=?",
                             (json.dumps(packed), user_id, key))
                conn.commit()
            finally:
                conn.close()
            done += 1
        except Exception:
            _log.warning("Compressing dynasty copy %s failed", key, exc_info=True)
    if done:
        _log.info(f"Compressed {done} dynasty copies")
        try:
            conn = _connect()
            conn.execute("VACUUM")
            conn.close()
        except Exception:
            _log.warning("VACUUM after compressing dynasty copies failed", exc_info=True)
    return done


def disk_status() -> dict:
    """Size of the saves database and the free space on its disk, in MB."""
    import shutil
    path = Path(_db_path)
    out = {"db_mb": 0.0, "free_mb": None, "total_mb": None}
    size = 0
    for extra in ("", "-wal", "-journal"):
        try:
            size += Path(str(path) + extra).stat().st_size
        except OSError:
            pass
    out["db_mb"] = round(size / 1e6, 1)
    # Space freed inside the database by deleted saves. The file keeps its
    # size, but new saves reuse this space before the file grows.
    try:
        conn = sqlite3.connect(str(path))
        try:
            pages = conn.execute("PRAGMA freelist_count").fetchone()[0]
            page = conn.execute("PRAGMA page_size").fetchone()[0]
        finally:
            conn.close()
        out["reusable_mb"] = round(pages * page / 1e6, 1)
    except sqlite3.Error:
        out["reusable_mb"] = None
    try:
        du = shutil.disk_usage(str(path.parent))
        out["free_mb"] = round(du.free / 1e6, 1)
        out["total_mb"] = round(du.total / 1e6, 1)
    except OSError:
        pass
    return out


def box_score_bytes_by_session(user_id: str = "default") -> dict:
    """Bytes of stored game results per session id."""
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT substr(save_key, 1, instr(save_key, '__') - 1) AS sid, SUM(length(data)) "
            "FROM saves WHERE user_id=? AND save_type=? GROUP BY sid", (user_id, _BOX_SCORE_TYPE)).fetchall()
        return {r[0]: int(r[1] or 0) for r in rows}
    finally:
        conn.close()


def list_dynasties(user_id: str = "default") -> list[dict]:
    """List saved dynasties (metadata only)."""
    return list_saves("dynasty", user_id=user_id)


def delete_dynasty(save_key: str, user_id: str = "default"):
    """Delete a saved dynasty."""
    delete_blob("dynasty", save_key, user_id=user_id)


# ═══════════════════════════════════════════════════════════════
# BOX SCORES — persist full game results for the stats site
# ═══════════════════════════════════════════════════════════════

_BOX_SCORE_TYPE = "box_score"


def _box_key(session_id: str, week: int, home_team: str, away_team: str) -> str:
    """Deterministic save_key for a single box score."""
    return f"{session_id}__w{week}__{away_team}_at_{home_team}"


def save_box_score(
    session_id: str,
    week: int,
    home_team: str,
    away_team: str,
    full_result: dict,
    user_id: str = "default",
):
    """Persist a single game's full_result to the database."""
    key = _box_key(session_id, week, home_team, away_team)
    label = f"W{week} {away_team} @ {home_team}"
    save_blob(_BOX_SCORE_TYPE, key, full_result, label=label, user_id=user_id)


def load_box_score(
    session_id: str,
    week: int,
    home_team: str,
    away_team: str,
    user_id: str = "default",
) -> Optional[dict]:
    """Load a single box score from the database. Returns None if not found."""
    key = _box_key(session_id, week, home_team, away_team)
    return load_blob(_BOX_SCORE_TYPE, key, user_id=user_id)


def delete_box_scores_for_session(session_id: str, user_id: str = "default"):
    """Delete all box scores belonging to a session."""
    conn = _connect()
    try:
        conn.execute(
            "DELETE FROM saves WHERE user_id=? AND save_type=? AND save_key LIKE ?",
            (user_id, _BOX_SCORE_TYPE, f"{session_id}__%"),
        )
        conn.commit()
    finally:
        conn.close()


def iter_box_scores(session_id: str, user_id: str = "default"):
    """Yield (save_key, raw JSON text) for every stored box score of a session,
    one row at a time so a whole season never sits in memory as text."""
    conn = _connect()
    try:
        cur = conn.execute(
            "SELECT save_key, data FROM saves WHERE user_id=? AND save_type=? AND save_key LIKE ?",
            (user_id, _BOX_SCORE_TYPE, f"{session_id}__%"),
        )
        for row in cur:
            yield row[0], row[1]
    finally:
        conn.close()


def box_score_keys(session_id: str, user_id: str = "default") -> set:
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT save_key FROM saves WHERE user_id=? AND save_type=? AND save_key LIKE ?",
            (user_id, _BOX_SCORE_TYPE, f"{session_id}__%"),
        ).fetchall()
        return {r[0] for r in rows}
    finally:
        conn.close()


class BoxScoreReader:
    """Read single box scores by key over one open connection."""

    def __init__(self, user_id: str = "default"):
        self.user_id = user_id
        self.conn = _connect()

    def get(self, save_key: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT data FROM saves WHERE user_id=? AND save_type=? AND save_key=?",
            (self.user_id, _BOX_SCORE_TYPE, save_key),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def close(self):
        self.conn.close()


def put_box_score_rows(session_id: str, rows, user_id: str = "default"):
    """Write raw box score JSON under a session. rows is an iterable of
    (key suffix after the session id, e.g. "__w3__A_at_B", JSON text)."""
    now = time.time()
    conn = _connect()
    try:
        conn.executemany(
            """
            INSERT INTO saves (user_id, save_type, save_key, label, data, created_at, updated_at)
            VALUES (?, ?, ?, '', ?, ?, ?)
            ON CONFLICT(user_id, save_type, save_key)
            DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at
            """,
            ((user_id, _BOX_SCORE_TYPE, session_id + suffix, data, now, now)
             for suffix, data in rows),
        )
        conn.commit()
    finally:
        conn.close()


def copy_box_scores(src_session_id: str, dst_session_id: str, user_id: str = "default"):
    now = time.time()
    conn = _connect()
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO saves (user_id, save_type, save_key, label, data, created_at, updated_at)
            SELECT user_id, save_type, ? || substr(save_key, ?), label, data, ?, ?
            FROM saves WHERE user_id=? AND save_type=? AND save_key LIKE ?
            """,
            (dst_session_id, len(src_session_id) + 1, now, now,
             user_id, _BOX_SCORE_TYPE, f"{src_session_id}__%"),
        )
        conn.commit()
    finally:
        conn.close()


def keep_only_box_scores(session_id: str, keep_keys, user_id: str = "default") -> int:
    """Delete a session's box scores except the given keys (full save
    keys). Box scores only matter for the season being played, so a save
    keeps its current season's games and nothing older. Returns rows
    deleted. After deleting, the write ahead log is truncated so the freed
    space is usable even when the disk was full."""
    keep = set(keep_keys)
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT save_key FROM saves WHERE user_id=? AND save_type=? AND save_key LIKE ?",
            (user_id, _BOX_SCORE_TYPE, f"{session_id}__%"),
        ).fetchall()
        stale = [k for (k,) in rows if k not in keep]
        if stale:
            conn.executemany(
                "DELETE FROM saves WHERE user_id=? AND save_type=? AND save_key=?",
                [(user_id, _BOX_SCORE_TYPE, k) for k in stale],
            )
            conn.commit()
            try:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error:
                pass
        return len(stale)
    finally:
        conn.close()


def prune_orphan_box_scores(active_session_ids, user_id: str = "default") -> int:
    """Delete box_score rows whose session_id isn't in active_session_ids.

    Box scores survive in the DB until their session is explicitly deleted
    or evicted, so abandoned sessions accumulate stale rows that downstream
    consumers (the vroomtv hub) surface as ghost college leagues. Run after
    create_session and before /export/db to keep the snapshot honest.
    """
    active = set(active_session_ids)
    conn = _connect()
    try:
        # A season with a live save is not abandoned: it reopens from the
        # save and reads its box scores back from these rows.
        active.update(r[0] for r in conn.execute(
            "SELECT save_key FROM saves WHERE user_id=? AND save_type='college_live'",
            (user_id,),
        ).fetchall())
        rows = conn.execute(
            "SELECT save_key FROM saves WHERE user_id=? AND save_type=?",
            (user_id, _BOX_SCORE_TYPE),
        ).fetchall()
        stale = []
        for (key,) in rows:
            sid = key.split("__w", 1)[0]
            if sid not in active:
                stale.append(key)
        if stale:
            conn.executemany(
                "DELETE FROM saves WHERE user_id=? AND save_type=? AND save_key=?",
                [(user_id, _BOX_SCORE_TYPE, k) for k in stale],
            )
            conn.commit()
        return len(stale)
    finally:
        conn.close()


def save_box_scores_bulk(
    session_id: str,
    games: list,
    user_id: str = "default",
):
    """Save box scores for a list of completed Game objects in one transaction."""
    now = time.time()
    conn = _connect()
    try:
        rows = []
        for game in games:
            fr = getattr(game, "full_result", None)
            if not fr or not getattr(game, "completed", False):
                continue
            key = _box_key(session_id, game.week, game.home_team, game.away_team)
            label = f"W{game.week} {game.away_team} @ {game.home_team}"
            blob = json.dumps(fr, default=str)
            rows.append((user_id, _BOX_SCORE_TYPE, key, label, blob, now, now))
        if rows:
            conn.executemany(
                """
                INSERT INTO saves (user_id, save_type, save_key, label, data, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, save_type, save_key)
                DO UPDATE SET data=excluded.data, label=excluded.label, updated_at=excluded.updated_at
                """,
                rows,
            )
            conn.commit()
            _log.debug(f"Bulk-saved {len(rows)} box scores for session {session_id}")
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# COMMISSIONER MODE PERSISTENCE
# ═══════════════════════════════════════════════════════════════

def save_commissioner_dynasty(dynasty, save_key: str = "current", user_id: str = "default"):
    """Save a WVLCommissionerDynasty to the database."""
    data = dynasty.to_dict()
    save_blob("wvl_commissioner", save_key, data,
              label=dynasty.dynasty_name, user_id=user_id)
    _log.info(f"Saved commissioner dynasty '{dynasty.dynasty_name}' for user={user_id}")


def load_commissioner_dynasty(save_key: str = "current", user_id: str = "default"):
    """Load a WVLCommissionerDynasty. Returns the dynasty or None."""
    data = load_blob("wvl_commissioner", save_key, user_id=user_id)
    if data is None:
        return None
    try:
        from engine.wvl_commissioner import WVLCommissionerDynasty
        return WVLCommissionerDynasty.from_dict(data)
    except Exception as e:
        _log.warning(f"Failed to deserialize commissioner dynasty: {e}")
        return None


def delete_commissioner_dynasty(save_key: str = "current", user_id: str = "default"):
    """Delete a saved commissioner dynasty."""
    delete_blob("wvl_commissioner", save_key, user_id=user_id)


def list_commissioner_dynasties(user_id: str = "default") -> list:
    """List saved commissioner dynasties."""
    return list_saves("wvl_commissioner", user_id=user_id)


def save_hall_of_fame_entry(entry_data: dict, player_key: str, user_id: str = "default"):
    """Save an individual Hall of Fame entry as a permanent artifact."""
    save_blob("hall_of_fame", player_key, entry_data,
              label=entry_data.get("full_name", player_key), user_id=user_id)


def load_hall_of_fame(user_id: str = "default") -> list:
    """Load all Hall of Fame entries."""
    metas = list_saves("hall_of_fame", user_id=user_id)
    entries = []
    for meta in metas:
        data = load_blob("hall_of_fame", meta["save_key"], user_id=user_id)
        if data:
            entries.append(data)
    return entries


# ═══════════════════════════════════════════════════════════════
# AUTO-INITIALIZE on import
# ═══════════════════════════════════════════════════════════════

_RESET_MARK_FILE = ".saves_reset_2026_12_05"


def reset_saves_file_once() -> bool:
    """One time reset the owner asked for on 2026-12-05: no game on the
    server was in use, and the 1 GB volume was full (0 MB free), so SQLite
    could not even delete rows (a delete has to write the WAL first). This
    removes the saves database file itself, starts a fresh one and carries
    the saved playbooks over. Runs on the Fly server only, once: a marker
    file next to the database stops it from running again. Starting a fresh
    file also keeps the hub restore from pulling old saves back, since that
    only runs when the file is missing."""
    path = _db_path
    marker = path.parent / _RESET_MARK_FILE
    if not _os.environ.get("FLY_APP_NAME") or _os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    if marker.exists() or not path.exists():
        return False
    books = []
    try:
        ro = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        books = ro.execute(
            "SELECT user_id, save_type, save_key, label, data, created_at, updated_at "
            "FROM saves WHERE save_type='playbook'").fetchall()
        ro.close()
    except Exception:
        _log.warning("Could not read playbooks before the reset", exc_info=True)
    for suffix in ("", "-wal", "-shm", "-journal", ".restore"):
        try:
            Path(str(path) + suffix).unlink()
        except FileNotFoundError:
            pass
        except OSError:
            _log.warning("Could not remove %s%s", path, suffix, exc_info=True)
    init_db()
    if books:
        conn = _connect()
        try:
            conn.executemany(
                "INSERT OR REPLACE INTO saves (user_id, save_type, save_key, label, data, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)", [tuple(b) for b in books])
            conn.commit()
        finally:
            conn.close()
    try:
        marker.write_text(f"Saves reset at {time.time()}; kept {len(books)} playbooks.\n")
    except OSError:
        _log.warning("Could not write the reset marker", exc_info=True)
    # The row level clear has nothing left to do.
    try:
        save_blob("maintenance", "clear_saved_games_2026_12_05", {"deleted": 0, "by": "file reset"})
    except Exception:
        pass
    _log.warning("Saves database reset at the owner's request; kept %d playbooks", len(books))
    return True


try:
    reset_saves_file_once()
except Exception as e:
    _log.warning(f"Saves reset failed: {e}", exc_info=True)

try:
    init_db()
except Exception as e:
    _log.warning(f"Failed to initialize database on import: {e}")
