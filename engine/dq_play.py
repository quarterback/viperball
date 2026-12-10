"""Fantasy actions shared by the Biscuit pages and the MCP server.

Each action changes the session's draft or the account and returns a plain
sentence for the person. Each raises ValueError with a sentence to show when
the action can't be done.
"""
from __future__ import annotations

import time
from typing import Dict, List, Optional, Tuple

from engine import dq_account, dq_fantasy, dq_service


def _week(sess: Dict, season) -> Tuple[int, List, Dict]:
    week, games = dq_service.fantasy_week(sess, season)
    if week is None:
        raise ValueError("No games left this season, so there is no contest to build a lineup for.")
    draft = dq_fantasy.state(sess)["draft"].setdefault(str(week), {})
    return week, games, draft


def add(session_id: str, sess: Dict, season, pid: str, slot: str = "") -> str:
    week, games, draft = _week(sess, season)
    p = next((x for x in dq_fantasy.pool(sess, season, games) if x["pid"] == str(pid)), None)
    if p is None:
        raise ValueError("That player isn't playing this week. Choose someone from the player pool.")
    if slot and slot not in dict((s, 1) for s, _, _ in dq_fantasy.SLOTS):
        raise ValueError(f"There is no slot called {slot}. Slots: "
                         + ", ".join(s for s, _, _ in dq_fantasy.SLOTS) + ".")
    if slot and slot not in draft and dq_fantasy.slot_ok(slot, p["pos"]) \
            and not any(x["pid"] == p["pid"] for x in draft.values()):
        draft[slot] = p
    else:
        dq_fantasy.add(draft, p)
    return f"{p['name']} added to your lineup"


def remove(session_id: str, sess: Dict, season, slot: str) -> str:
    _, _, draft = _week(sess, season)
    gone = draft.pop(str(slot), None)
    return f"{gone['name']} removed from your lineup" if gone else "Lineup unchanged"


def clear(session_id: str, sess: Dict, season) -> str:
    _, _, draft = _week(sess, season)
    draft.clear()
    return "Lineup cleared"


def fill(session_id: str, sess: Dict, season, mode: str = "best", seed: Optional[int] = None) -> str:
    if mode not in ("best", "quick"):
        raise ValueError("Fill takes best (the best projections the money allows) or quick (a random quick pick).")
    week, games, draft = _week(sess, season)
    if len(draft) >= len(dq_fantasy.SLOTS):
        raise ValueError("Your lineup is full. Remove a player to fill that slot.")
    players = dq_fantasy.pool(sess, season, games)
    done = dq_fantasy.fill(draft, players, mode, seed=int(time.time() * 1000) if seed is None else seed)
    names = ", ".join(draft[s]["name"] for s in done)
    verb = "Quick Pick filled" if mode == "quick" else "Filled"
    dq_account.log("fantasy_fill", session_id, {"week": week, "mode": mode, "slots": len(done)})
    return (f"{verb} {len(done)} slot{'s' if len(done) != 1 else ''}: {names}. "
            f"${dq_fantasy.CAP - dq_fantasy.salary(draft):,} left under the cap.")


def enter(session_id: str, sess: Dict, season, key: str) -> str:
    week, _, draft = _week(sess, season)
    contest = next((c for c in dq_fantasy.CONTESTS if c[0] == key), None)
    if contest is None:
        raise ValueError("Choose a contest: " + ", ".join(f"{k} ({n})" for k, n, _, _ in dq_fantasy.CONTESTS) + ".")
    if len(draft) < len(dq_fantasy.SLOTS):
        raise ValueError(f"Fill all {len(dq_fantasy.SLOTS)} slots before you enter. "
                         f"{len(dq_fantasy.SLOTS) - len(draft)} are still open.")
    if dq_fantasy.salary(draft) > dq_fantasy.CAP:
        raise ValueError(f"Your lineup is ${dq_fantasy.salary(draft) - dq_fantasy.CAP:,} over the cap. "
                         "Swap a player for a cheaper one.")
    lineup = [dict(draft[s], slot=s) for s, _, _ in dq_fantasy.SLOTS]
    dq_account.enter_contest(session_id, getattr(season, "name", "Season"), week, key, contest[2], lineup)
    dq_account.log("fantasy_entry", session_id, {"week": week, "contest": key, "fee": contest[2],
                                                 "salary": dq_fantasy.salary(draft)})
    return f"Entered the {contest[1]} for ₳{contest[2]:,}. You'll see results after the week's games."
