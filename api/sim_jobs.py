"""Background sim jobs for college seasons.

A sim button used to hold its web request open until the games finished.
A week takes about half a minute and the rest of a season takes many
minutes, so phones dropped the request and were left on a dead form URL.

Now the button starts a job and the page comes straight back. The job runs
in its own thread with its own event loop, so a dropped connection can't
cancel it, and the slow box score and save writes stay off the server's
main loop. The season page asks for the job's state every few seconds and
reloads when it ends. One job runs per session at a time.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Optional

from fastapi import HTTPException

_log = logging.getLogger("viperball.sim_jobs")

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="simjob")
_jobs: dict[str, "Job"] = {}
_lock = threading.Lock()

LABELS = {
    "week": "Simulating week {week}",
    "rest": "Simulating the rest of the regular season",
    "bowls": "Playing the bowls",
    "playoffs": "Playing the playoffs",
    # Dynasty steps that touch every program. On a full league they take
    # minutes, long enough for a phone to drop the request and retry it.
    "advance": "Moving to the offseason",
    "finalize": "Finalizing the offseason",
    "portal_round": "Playing a portal round",
    "portal_rest": "Playing the rest of the portal",
}


@dataclass
class Job:
    session_id: str
    what: str
    label: str
    started_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None
    progress: str = ""
    error: Optional[str] = None
    start_week: Optional[int] = None
    landing: Optional[str] = None      # where the browser goes when it ends

    @property
    def running(self) -> bool:
        return self.finished_at is None

    def to_dict(self) -> dict:
        return {
            "what": self.what,
            "label": self.label,
            "running": self.running,
            "progress": self.progress,
            "error": self.error,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "elapsed": round((self.finished_at or time.time()) - self.started_at),
            "start_week": self.start_week,
        }


def get(session_id: str) -> Optional[Job]:
    return _jobs.get(session_id)


def running(session_id: str) -> bool:
    job = _jobs.get(session_id)
    return job is not None and job.running


def clear(session_id: str):
    """Forget a finished job (after its result has been shown)."""
    with _lock:
        job = _jobs.get(session_id)
        if job is not None and not job.running:
            del _jobs[session_id]


def start(session_id: str, what: str) -> Job:
    """Start a sim job, or return the one already running for the session."""
    import api.main as A
    if what not in LABELS:
        raise ValueError(what)
    session = A._get_session(session_id)
    with _lock:
        job = _jobs.get(session_id)
        if job is not None and job.running:
            return job
        week = None
        season = session.get("season")
        if season is not None:
            week = season.get_last_completed_week() + 1
        job = Job(session_id, what, LABELS[what].format(week=week), start_week=week)
        _jobs[session_id] = job
    _executor.submit(_run, job, session)
    return job


def _run(job: Job, session: dict):
    try:
        asyncio.run(_steps(job, session))
    except HTTPException as exc:
        job.error = str(exc.detail)
    except Exception as exc:  # the page shows this instead of a dead request
        _log.exception("sim job failed for %s", job.session_id)
        job.error = f"The sim stopped with an error: {exc}"
    finally:
        if not _save(job.session_id, session):
            warning = session.get("_save_error") or "The latest progress could not be saved."
            job.error = f"{job.error} {warning}" if job.error else warning
        job.finished_at = time.time()


def _save(session_id: str, session: dict):
    from engine import live_saves
    return live_saves.save(session_id, session)


async def _steps(job: Job, session: dict):
    import api.main as A
    sid = job.session_id
    session["last_accessed"] = time.time()
    if job.what == "week":
        await A.simulate_week(sid, A.SimulateWeekRequest())
    elif job.what == "rest":
        # Week by week rather than one call, so the page can show progress
        # and a restart mid season keeps every finished week.
        season = session["season"]
        total = season.get_total_weeks()
        while session.get("phase") == "regular":
            nxt = season.get_last_completed_week() + 1
            job.progress = f"Week {nxt} of {total}"
            result = await A.simulate_week(sid, A.SimulateWeekRequest())
            session["last_accessed"] = time.time()
            if not result.get("games"):
                break
            if session.get("phase") == "regular" and not _save(sid, session):
                # Stop before accumulating another unsaved week. The final
                # checkpoint retries once and the page reports any failure.
                raise HTTPException(503, "The sim paused because a checkpoint could not be saved.")
        job.progress = ""
    elif job.what == "bowls":
        await A.run_bowls(sid)
    elif job.what == "playoffs":
        await A.run_playoffs(sid)
    elif job.what == "advance":
        A.dynasty_advance(sid)
    elif job.what == "finalize":
        A.offseason_complete(sid)
    elif job.what == "portal_round":
        A._portal_round(session)
    elif job.what == "portal_rest":
        # Round by round, so the page can say which round is playing.
        off = session.get("offseason") or {}
        from engine.transfer_portal import PORTAL_ROUNDS as total
        while off.get("phase") == "portal":
            job.progress = f"Round {off.get('portal_round', 1)} of {total}"
            A._portal_round(session)
        job.progress = ""
