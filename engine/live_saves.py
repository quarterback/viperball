"""Live saves: a whole college session (season, dynasty, portal, injuries,
DraftyQueenz) stored so it can be reopened and played on from any device,
after a restart, or from a downloaded save file.

The session is pickled because the engine's season and dynasty objects have
no complete JSON form. Game results (full_result) are the bulk of a season
and already live in the box_score rows, so the pickle stores a small marker
for each one and reads them back from those rows when the save is opened.

Pickles can run code when loaded, so every pickle carries an HMAC made with
a secret that never leaves the server: VIPERBALL_SAVE_SECRET if set,
otherwise a key file kept next to the database (not inside it, because the
database is exported to the hub). A file or row whose signature does not
match is refused before anything is unpickled.

A save written before an engine change that renames or removes a class can
fail to open. That is reported as a plain error; nothing is half loaded.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import hmac
import io
import json
import logging
import os
import pickle
import secrets
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from engine import db as vdb

_log = logging.getLogger("viperball.live_saves")

LIVE_TYPE = "college_live"
META_TYPE = "college_live_meta"
FILE_FORMAT = "viperball-save"
FILE_VERSION = 1

# Session keys that are bookkeeping for this process, not game state.
_SKIP_KEYS = {"last_accessed"}

_secret_lock = threading.Lock()
_secret_cache: Optional[bytes] = None


class SaveError(Exception):
    """A save could not be written or opened. The message is user facing."""


def _secret() -> bytes:
    global _secret_cache
    if _secret_cache is not None:
        return _secret_cache
    with _secret_lock:
        if _secret_cache is not None:
            return _secret_cache
        env = os.environ.get("VIPERBALL_SAVE_SECRET")
        if env:
            _secret_cache = env.encode()
            return _secret_cache
        path = Path(vdb.get_db_path()).parent / ".save_secret"
        try:
            _secret_cache = path.read_bytes().strip()
        except FileNotFoundError:
            path.parent.mkdir(parents=True, exist_ok=True)
            key = secrets.token_hex(32).encode()
            fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(key)
            _secret_cache = key
        return _secret_cache


def _sign(data: bytes) -> str:
    return hmac.new(_secret(), data, hashlib.sha256).hexdigest()


def _verify(data: bytes, sig: str) -> bool:
    return hmac.compare_digest(_sign(data), sig or "")


# ── Pickling with box score markers ─────────────────────────────────────

def _games(session: dict):
    season = session.get("season")
    if season is None:
        return
    yield from getattr(season, "schedule", ()) or ()
    yield from getattr(season, "playoff_bracket", ()) or ()
    for bg in getattr(season, "bowl_games", ()) or ():
        g = getattr(bg, "game", None)
        if g is not None:
            yield g


def _suffix(game) -> str:
    # Matches engine.db._box_key with the session id removed.
    return f"__w{game.week}__{game.away_team}_at_{game.home_team}"


def _pack(session_id: str, session: dict) -> bytes:
    """Pickle a session, leaving out game results that are in box_score rows.

    Writes any completed game result that is missing from those rows first,
    so every marker can be resolved when the save is opened."""
    stored = {k[len(session_id):] for k in vdb.box_score_keys(session_id)}
    markers: dict[int, str] = {}
    missing = []
    for g in _games(session):
        fr = getattr(g, "full_result", None)
        if not fr or not getattr(g, "completed", False):
            continue
        sfx = _suffix(g)
        if sfx not in stored:
            missing.append(g)
        markers[id(fr)] = sfx
    if missing:
        vdb.save_box_scores_bulk(session_id, missing)

    state = {k: v for k, v in session.items() if k not in _SKIP_KEYS}
    buf = io.BytesIO()

    class _Pickler(pickle.Pickler):
        def persistent_id(self, obj):
            if type(obj) is dict:
                sfx = markers.get(id(obj))
                if sfx is not None:
                    return ("box", sfx)
            return None

    _Pickler(buf, protocol=pickle.HIGHEST_PROTOCOL).dump(state)
    return gzip.compress(buf.getvalue(), 6)


def _unpack(packed: bytes, session_id: str) -> dict:
    """Unpickle a verified payload, reading each game result from the
    session's box_score rows as its marker comes up."""
    reader = vdb.BoxScoreReader()

    class _Unpickler(pickle.Unpickler):
        def persistent_load(self, pid):
            if isinstance(pid, tuple) and len(pid) == 2 and pid[0] == "box":
                return reader.get(session_id + pid[1])
            raise pickle.UnpicklingError("unknown marker")

    try:
        state = _Unpickler(io.BytesIO(gzip.decompress(packed))).load()
    except Exception as exc:
        _log.warning("live save failed to unpickle: %s", exc, exc_info=True)
        reader.close()
        raise SaveError(
            "This save was made by an older version of the game and can't be opened."
        ) from exc
    reader.close()
    if not isinstance(state, dict) or "season" not in state:
        raise SaveError("This save is damaged.")
    now = time.time()
    state["last_accessed"] = now
    state.setdefault("created_at", now)
    return state


def summary(session: dict) -> dict:
    season = session.get("season")
    dynasty = session.get("dynasty")
    return {
        "name": getattr(season, "name", "Season") if season else "Season",
        "team_count": len(getattr(season, "teams", {}) or {}) if season else 0,
        "games_played": sum(1 for g in season.schedule if g.completed) if season else 0,
        "total_games": len(season.schedule) if season else 0,
        "champion": getattr(season, "champion", None) if season else None,
        "is_dynasty": dynasty is not None,
        "dynasty_name": getattr(dynasty, "dynasty_name", None),
        "dynasty_year": getattr(dynasty, "current_year", None),
        "phase": session.get("phase"),
        "saved_at": time.time(),
    }


def _label(meta: dict) -> str:
    if meta.get("is_dynasty") and meta.get("dynasty_name"):
        return f"{meta['dynasty_name']} ({meta.get('dynasty_year')})"
    return meta.get("name") or "Season"


# ── Server side saves ────────────────────────────────────────────────────

_write_locks: dict[str, threading.Lock] = {}
_write_locks_guard = threading.Lock()


def _lock_for(session_id: str) -> threading.Lock:
    with _write_locks_guard:
        return _write_locks.setdefault(session_id, threading.Lock())


def save(session_id: str, session: dict) -> bool:
    """Write the live save for a session. Returns False if there is nothing
    to save. Raises nothing: a failed save is logged and the game goes on."""
    if not session or session.get("season") is None:
        return False
    with _lock_for(session_id):
        try:
            packed = _pack(session_id, session)
            meta = summary(session)
            prev = vdb.load_blob(META_TYPE, session_id) or {}
            if prev.get("custom_label"):
                meta["custom_label"] = prev["custom_label"]
            label = meta.get("custom_label") or _label(meta)
            vdb.save_blob(LIVE_TYPE, session_id, {
                "v": FILE_VERSION,
                "sig": _sign(packed),
                "data": base64.b64encode(packed).decode("ascii"),
            }, label=label)
            vdb.save_blob(META_TYPE, session_id, meta, label=label)
            return True
        except Exception:
            _log.warning("live save failed for %s", session_id, exc_info=True)
            return False


def exists(session_id: str) -> bool:
    return vdb.load_blob(META_TYPE, session_id) is not None


def load(session_id: str) -> Optional[dict]:
    """Open a live save. Returns None if there is none; raises SaveError if
    it exists but can't be opened."""
    row = vdb.load_blob(LIVE_TYPE, session_id)
    if row is None:
        return None
    try:
        packed = base64.b64decode(row["data"])
    except Exception as exc:
        raise SaveError("This save is damaged.") from exc
    if not _verify(packed, row.get("sig")):
        raise SaveError("This save was written by a different server and can't be opened here.")
    return _unpack(packed, session_id)


def list_all() -> list[dict]:
    out = []
    for row in vdb.list_saves(save_type=META_TYPE):
        meta = vdb.load_blob(META_TYPE, row["save_key"]) or {}
        meta["session_id"] = row["save_key"]
        meta["label"] = row.get("label") or _label(meta)
        meta["updated_at"] = row.get("updated_at")
        out.append(meta)
    return out


def rename(session_id: str, name: str):
    meta = vdb.load_blob(META_TYPE, session_id)
    if meta is None:
        return
    meta["custom_label"] = name
    vdb.save_blob(META_TYPE, session_id, meta, label=name)
    vdb.update_save_label(LIVE_TYPE, session_id, name)


def delete(session_id: str):
    vdb.delete_blob(LIVE_TYPE, session_id)
    vdb.delete_blob(META_TYPE, session_id)


def fork(session_id: str, new_session_id: str) -> bool:
    row = vdb.load_blob(LIVE_TYPE, session_id)
    meta = vdb.load_blob(META_TYPE, session_id)
    if row is None or meta is None:
        return False
    vdb.copy_box_scores(session_id, new_session_id)
    label = (meta.get("custom_label") or _label(meta)) + " (copy)"
    meta = {**meta, "custom_label": label}
    vdb.save_blob(LIVE_TYPE, new_session_id, row, label=label)
    vdb.save_blob(META_TYPE, new_session_id, meta, label=label)
    return True


# ── Save files ───────────────────────────────────────────────────────────
# A save file is gzip compressed JSON lines:
#   1. header {"format", "version", "label", "summary", "sig"}
#   2. {"session": base64 pickle}
#   3+. {"k": key suffix, "d": box score JSON text}, one per game

def write_file(session_id: str, session: dict) -> tuple[str, str]:
    """Write a save file to a temp path. Returns (path, download filename)."""
    if session.get("season") is None:
        raise SaveError("There is no season to save.")
    with _lock_for(session_id):
        packed = _pack(session_id, session)
    meta = summary(session)
    label = _label(meta)
    fd, path = tempfile.mkstemp(prefix="viperball_save_", suffix=".gz")
    os.close(fd)
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=6) as fh:
        fh.write(json.dumps({"format": FILE_FORMAT, "version": FILE_VERSION,
                             "label": label, "summary": meta,
                             "sig": _sign(packed)}) + "\n")
        fh.write(json.dumps({"session": base64.b64encode(packed).decode("ascii")}) + "\n")
        for key, data in vdb.iter_box_scores(session_id):
            fh.write(json.dumps({"k": key[len(session_id):], "d": data}) + "\n")
    safe = "".join(c if c.isalnum() else "_" for c in label).strip("_") or "season"
    return path, f"{safe}.viperball"


def read_file(path: str, new_session_id: str) -> dict:
    """Open a save file into a new session id. Writes its box scores and a
    live save under that id and returns the session dict."""
    try:
        fh = gzip.open(path, "rt", encoding="utf-8")
        header = json.loads(fh.readline())
    except Exception as exc:
        raise SaveError("That file isn't a Viperball save.") from exc
    with fh:
        if header.get("format") != FILE_FORMAT:
            raise SaveError("That file isn't a Viperball save.")
        if header.get("version") != FILE_VERSION:
            raise SaveError("This save file is from a different version of the game.")
        try:
            packed = base64.b64decode(json.loads(fh.readline())["session"])
        except Exception as exc:
            raise SaveError("This save file is damaged.") from exc
        if not _verify(packed, header.get("sig")):
            raise SaveError(
                "This save file was made on a different server. Set the same "
                "VIPERBALL_SAVE_SECRET on both servers to move saves between them."
            )
        def _rows():
            for line in fh:
                if line.strip():
                    row = json.loads(line)
                    yield row["k"], row["d"]
        try:
            vdb.put_box_score_rows(new_session_id, _rows())
        except Exception as exc:
            vdb.delete_box_scores_for_session(new_session_id)
            raise SaveError("This save file is damaged.") from exc
    try:
        session = _unpack(packed, new_session_id)
    except SaveError:
        vdb.delete_box_scores_for_session(new_session_id)
        raise
    save(new_session_id, session)
    return session
