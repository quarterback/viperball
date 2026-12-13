"""Closing lines: what Biscuit's book posted for each game, kept after the game.

When a week settles, every finished game on the book's board gets one row:
the moneyline, spread and total as the board last showed them, and the final
score. Rows go to the dq_lines table (one per save, season and game) and to a
plain CSV beside the database, data/closing_lines/<save>.csv, so an agent or a
person can read past prices without the app. The book's own fair price stays
private, as everywhere else.
"""
from __future__ import annotations

import csv
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

from engine import db as vdb

FIELDS = ["season", "week", "game_id", "home", "away", "home_ml", "away_ml", "home_chance", "away_chance",
          "spread_home", "total", "home_score", "away_score", "winner", "winner_ml", "winner_chance", "upset"]

_ready = None


def _conn():
    global _ready
    conn = vdb._connect()
    if _ready != str(vdb.get_db_path()):
        conn.execute("""CREATE TABLE IF NOT EXISTS dq_lines (
            session_id TEXT NOT NULL, season TEXT NOT NULL, week INTEGER NOT NULL, game_id TEXT NOT NULL,
            row TEXT NOT NULL, recorded_at REAL NOT NULL,
            PRIMARY KEY (session_id, season, game_id))""")
        conn.commit()
        _ready = str(vdb.get_db_path())
    return conn


def csv_path(session_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "", session_id) or "save"
    return Path(vdb.get_db_path()).parent / "closing_lines" / f"{safe}.csv"


def _opt(markets: List[Dict], kind: str) -> Optional[Dict]:
    return next((m for m in markets if m.get("kind") == kind), None)


def _row(season_name: str, g: Dict, game) -> Dict:
    ml, sp, tot = _opt(g["markets"], "moneyline"), _opt(g["markets"], "spread"), _opt(g["markets"], "total")
    home, away = g["home"], g["away"]
    r = {"season": season_name, "week": g["week"], "game_id": g["key"], "home": home, "away": away,
         "home_score": getattr(game, "home_score", None), "away_score": getattr(game, "away_score", None)}
    if ml:
        oh, oa = ml["options"][0], ml["options"][1]
        tot_p = (oh["book_p"] + oa["book_p"]) or 1
        r.update(home_ml=oh["american"], away_ml=oa["american"],
                 home_chance=round(oh["book_p"] / tot_p, 3), away_chance=round(oa["book_p"] / tot_p, 3))
    if sp:
        r["spread_home"] = sp["options"][0]["line"]
    if tot:
        r["total"] = tot["options"][0]["line"]
    hs, as_ = r["home_score"], r["away_score"]
    if hs is not None and as_ is not None and hs != as_:
        side = "home" if hs > as_ else "away"
        r["winner"] = home if side == "home" else away
        r["winner_ml"] = r.get(f"{side}_ml")
        r["winner_chance"] = r.get(f"{side}_chance")
        r["upset"] = "yes" if (r["winner_chance"] or 1) < 0.5 else "no"
    return r


def record(session_id: str, season, book) -> int:
    """Keep the closing line of every finished game on the book's boards not
    yet kept for this save and season. Returns how many rows were added."""
    if book is None or season is None:
        return 0
    from engine.dq_book import all_games, game_key
    name = getattr(season, "name", "") or ""
    done = {game_key(g): g for g in all_games(season) if g.completed}
    if not done:
        return 0
    conn = _conn()
    try:
        have = {r[0] for r in conn.execute("SELECT game_id FROM dq_lines WHERE session_id=? AND season=?",
                                           (session_id, name)).fetchall()}
        new = []
        for b in list(getattr(book, "boards", {}).values()):
            for g in b.get("games", []):
                if g["key"] in done and g["key"] not in have:
                    new.append(_row(name, g, done[g["key"]]))
                    have.add(g["key"])
        if not new:
            return 0
        import json
        conn.executemany("INSERT OR IGNORE INTO dq_lines (session_id, season, week, game_id, row, recorded_at) "
                         "VALUES (?,?,?,?,?,?)",
                         [(session_id, name, r["week"], r["game_id"], json.dumps(r), time.time()) for r in new])
        conn.commit()
    finally:
        conn.close()
    path = csv_path(session_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if fresh:
            w.writeheader()
        for r in sorted(new, key=lambda r: (r["week"], r["game_id"])):
            w.writerow(r)
    return len(new)


def lines(session_id: str, season: str = "", week: int = 0, team: str = "", upsets: bool = False) -> List[Dict]:
    import json
    q, args = "SELECT row FROM dq_lines WHERE session_id=?", [session_id]
    if season:
        q += " AND season=?"
        args.append(season)
    if week:
        q += " AND week=?"
        args.append(int(week))
    conn = _conn()
    try:
        rows = [json.loads(r[0]) for r in conn.execute(q + " ORDER BY week, game_id", args).fetchall()]
    finally:
        conn.close()
    if team:
        t = team.lower()
        rows = [r for r in rows if t in r["home"].lower() or t in r["away"].lower()]
    if upsets:
        rows = [r for r in rows if r.get("upset") == "yes"]
    return rows
