"""Viperball over MCP: league data, ratings and Biscuit fantasy for AI agents.

Served at ``/mcp`` on the main app (streamable HTTP, stateless, JSON
replies), and over stdio with ``python -m api.mcp_server`` for a local
client.

Set ``VIPERBALL_MCP_TOKEN`` to require ``Authorization: Bearer <token>`` (or
``?key=<token>``) on every request. With it unset the endpoint is open, like
the data exports. ``VIPERBALL_MCP_HOSTS`` adds hosts (comma separated) to
the ones the endpoint answers for.

Every read tool takes ``session_id``; leave it empty for the most recently
played save. Tools read the same functions as the stats site's data
exports (stats_site/league_data.py), so numbers match the site.
"""
from __future__ import annotations

import contextlib
import hmac
import os
from typing import Any, Dict, List, Optional

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from stats_site import league_data as ld

INSTRUCTIONS = """Viperball is a simulated women's college sport. This server reads a league
save and Biscuit, the site's play money app: a sportsbook, prediction markets, weekly fantasy
contests, Pick 'em (Higher or lower player lines), a Survivor pool, a Bracket challenge, a Best
ball league, and every game's lines for picking winners. Your job is to be the player's analyst:
find good choices across all of it, explain why, and keep score of your own calls.

Start with list_seasons and get_season_status. The player usually advances the season.
Each week:
1. review_recommendations: grade last week's calls and see which approaches are working.
2. Read the week: get_game_slate (every game), get_betting_board (lines and props),
   get_prediction_markets, get_pickem_lines (Higher or lower), get_pools (Survivor, Bracket,
   Best ball) and get_fantasy_slate. Dig in with get_matchup, get_team, search_players,
   get_player and get_leaders.
3. Recommend, and log each call with record_recommendation (a probability and an approach tag).

Ratings (0 to 100) exist before anyone plays, so early in the season weigh ratings over thin
stats. Pass through_week to see stats as they stood after a week. The book's prices carry a
deliberate error and a margin; an edge is a price whose implied chance is below yours.
Player and game IDs are stable for a season; game IDs read week|home|away.
The player may ask you to act as their concierge: place_bet (singles, parlays, boosts),
cash_out_bet, buy_market, sell_market, place_combo, Pick 'em, fantasy and pool entries all
place real play money tickets under the site's limits. Quote first, keep stakes sized to the
balance, and log your reasoning with record_recommendation.
The Toast Wallet (₶) holds money off the table: get_toast_wallet shows it, the exchange rates
and the account in dollars (put in, worth now, and the split between the betting result and
the currency result). move_to_toast and buy_bucks_with_toast move money at ₳1,350 per ₶.
Biscuit also lends play bucks (get_credit, borrow, repay) and runs personas, extra accounts that play
a set way (list_personas, set_persona). Every Biscuit tool plays as the active persona.
Write results as W 34-17 or L 24-17 and records as 7-3."""

READ = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
DRAFT = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
SPEND = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False)

mcp = MCPServer(
    name="viperball",
    title="Viperball",
    description="League data, player ratings and Biscuit fantasy for a Viperball save.",
    instructions=INSTRUCTIONS,
    website_url="https://viperball.fly.dev/stats/",
    version="1.0",
)


# ── sessions ─────────────────────────────────────────────────────────────

def _api():
    from stats_site.router import _get_api
    return _get_api()


def _sessions() -> List[Dict]:
    from stats_site.router import _find_all_sessions
    return _find_all_sessions()


def _open(session_id: str = ""):
    """(session_id, session, season) for an ID, or the latest save when empty."""
    api = _api()
    sid = (session_id or "").strip()
    if not sid:
        live = [s for s in _sessions()]
        if not live:
            raise ValueError("No saved seasons yet. Start a college season on the site first.")
        sid = live[-1]["session_id"]
    try:
        sess = api["get_session"](sid)
        season = api["require_season"](sess)
    except Exception:
        raise ValueError(f"No season with ID {sid}. Call list_seasons for the IDs.") from None
    return sid, sess, season


def _page(rows: List[Dict], limit: int, offset: int) -> Dict:
    limit = max(1, min(int(limit or 50), 500))
    offset = max(0, int(offset or 0))
    return {"total": len(rows), "offset": offset, "limit": limit,
            "next_offset": offset + limit if offset + limit < len(rows) else None,
            "rows": rows[offset: offset + limit]}


def _week_arg(v) -> Optional[int]:
    """None or empty means every week; 0 means before the first game."""
    return None if v in (None, "") else int(v)


# ── seasons ──────────────────────────────────────────────────────────────

@mcp.tool(annotations=READ)
def list_seasons() -> Dict:
    """Every college season save on the server, oldest first, with games played so far."""
    rows = [{k: s.get(k) for k in ("session_id", "name", "team_count", "games_played", "total_games",
                                    "champion", "is_dynasty", "dynasty_name", "dynasty_year")}
            for s in _sessions()]
    return {"seasons": rows, "latest": rows[-1]["session_id"] if rows else None}


@mcp.tool(annotations=READ)
def get_season_status(session_id: str = "") -> Dict:
    """Where a season stands: phase, weeks played, the next week, the fantasy week, the champion,
    conferences and team count."""
    sid, sess, season = _open(session_id)
    from engine import dq_service
    played = ld.completed_weeks(season)
    return {"session_id": sid, "season": getattr(season, "name", "Season"), "phase": sess.get("phase"),
            "teams": len(season.teams), "weeks_played": played, "last_week_played": played[-1] if played else None,
            "next_week": ld.current_week(season), "fantasy_week": dq_service.fantasy_week(sess, season)[0],
            "games_played": sum(1 for g in ld.all_games(season) if g.completed),
            "games_total": sum(1 for g in ld.all_games(season) if g.home_team and g.away_team),
            "champion": getattr(season, "champion", None),
            "conferences": sorted(set((getattr(season, "team_conferences", {}) or {}).values()))}


@mcp.tool(annotations=READ)
def get_schedule(session_id: str = "", week: int = 0, team: str = "", limit: int = 100, offset: int = 0) -> Dict:
    """Games, played or not, with game IDs (week|home|away) and scores once final.
    Filter by week and team."""
    _, _, season = _open(session_id)
    return _page(list(ld.schedule_rows(season, week or None, team or None)), limit, offset)


@mcp.tool(annotations=READ)
def get_standings(session_id: str = "", conference: str = "", limit: int = 100, offset: int = 0) -> Dict:
    """Standings with records and efficiency ratings, as the site's standings table."""
    sid, _, season = _open(session_id)
    from stats_site.router import _data_rows
    rows = _data_rows(_api(), season, sid, "standings")
    if conference:
        rows = [r for r in rows if r.get("conference") == conference]
    return _page(rows, limit, offset)


@mcp.tool(annotations=READ)
def get_team(team: str, session_id: str = "", through_week: Optional[int] = None) -> Dict:
    """One team: record, schemes, team ratings, depth by position, who is out, next games and
    the full roster with every rating."""
    _, _, season = _open(session_id)
    out = ld.team_profile(season, team, _week_arg(through_week))
    if out is None:
        raise ValueError(f"No team called {team}. Team names are as get_standings lists them.")
    return out


@mcp.tool(annotations=READ)
def get_matchup(team_a: str, team_b: str, session_id: str = "") -> Dict:
    """Two teams side by side: records, scoring, schemes, team ratings, who is out, their best
    players, and any games between them this season."""
    _, _, season = _open(session_id)
    out = ld.matchup(season, team_a, team_b)
    if out is None:
        raise ValueError("Both teams must exist. Team names are as get_standings lists them.")
    return out


# ── players ──────────────────────────────────────────────────────────────

@mcp.tool(annotations=READ)
def search_players(session_id: str = "", name: str = "", team: str = "", position: str = "",
                   conference: str = "", min_overall: int = 0, available_only: bool = False,
                   sort_by: str = "overall", through_week: Optional[int] = None, limit: int = 25, offset: int = 0) -> Dict:
    """Players with every rating and season totals, sorted on the server.

    sort_by takes a rating (overall, speed, hands, tackling...), fantasy_points, fantasy_ppg, games
    or a stat (tds, all_purpose_yards, tackles...). through_week limits totals to games up to that
    week. Positions: Zeroback, Viper, Halfback, Wingback, Slotback, Upback, Split End, Wide Monitor,
    Rover, Keeper, Defensive Line, and the line and kicking spots."""
    _, _, season = _open(session_id)
    return ld.search_players(season, team=team, position=position, conference=conference,
                             min_overall=min_overall, available_only=available_only, name=name,
                             sort_by=sort_by, through_week=_week_arg(through_week),
                             limit=max(1, min(limit, 200)), offset=max(0, offset))


@mcp.tool(annotations=READ)
def get_player(player_id: str, session_id: str = "", through_week: Optional[int] = None) -> Dict:
    """One player: profile, every rating, availability, season totals and game log."""
    _, _, season = _open(session_id)
    team, p = ld.find_player(season, player_id)
    if p is None:
        raise ValueError(f"No player with ID {player_id}. search_players gives IDs.")
    week = ld.current_week(season)
    row = ld.player_row(p, team, season, week, ld.unavailable(season, team, week))
    wk = _week_arg(through_week)
    row["totals"] = ld.season_totals(season, wk).get(player_id) or {"games": 0}
    row["game_log"] = ld.game_log(season, player_id, wk)
    return row


@mcp.tool(annotations=READ)
def get_player_game_log(player_id: str, session_id: str = "", through_week: Optional[int] = None) -> Dict:
    """A player's game by game box score lines with fantasy points."""
    _, _, season = _open(session_id)
    return {"player_id": player_id, "games": ld.game_log(season, player_id, _week_arg(through_week))}


@mcp.tool(annotations=READ)
def get_leaders(stat: str = "fantasy_points", session_id: str = "", position: str = "", conference: str = "",
                per_game: bool = False, min_games: int = 1, through_week: Optional[int] = None, limit: int = 20) -> Dict:
    """Rank one stat, optionally by position, conference or week.
    Examples include rushing_yards, kick_pass_receiving_yards, kick_pass_yards,
    kick_pass_yards_per_attempt, kicking_points, all_purpose_yards, tackles, sacks,
    def_ints, conversions, stops, series_plays, disruption, blocks and fantasy_points.
    per_game divides totals only. Rates already use their own denominators.
    For category leaders, season_stats includes the supporting totals and rates through that week.
    """
    _, _, season = _open(session_id)
    return {"stat": stat, "per_game": per_game,
            "leaders": ld.leaders(season, stat, position=position, conference=conference, min_games=min_games,
                                  through_week=_week_arg(through_week), per_game=per_game,
                                  limit=max(1, min(limit, 200)))}


@mcp.tool(annotations=READ)
def get_game(game_id: str, session_id: str = "", plays: int = 0) -> Dict:
    """One game by ID (week|home|away): score, team stats, every player's box score with fantasy
    points, drives, and the first `plays` plays of the play by play if asked."""
    _, _, season = _open(session_id)
    out = ld.game_detail(season, game_id, max(0, min(plays, 400)))
    if out is None:
        raise ValueError(f"No game {game_id}. Game IDs are week|home|away, as get_schedule lists them.")
    return out


@mcp.tool(annotations=READ)
def export_table(table: str, session_id: str = "", week: int = 0, team: str = "",
                 limit: int = 200, offset: int = 0) -> Dict:
    """Any of the site's flat data tables, a page at a time: games, team_games, player_games,
    players, plays, drives, standings, rosters, schedule, fantasy_pool, fantasy_results and the
    analytics_ tables. The same rows the CSV and JSON exports give."""
    sid, _, season = _open(session_id)
    from stats_site import data_export as dx
    from stats_site.router import _data_rows
    if table not in dx.TABLES:
        raise ValueError("Tables: " + ", ".join(dx.TABLES) + ".")
    out = _page(_data_rows(_api(), season, sid, table, str(week or ""), team), limit, offset)
    out["table"] = table
    return out


@mcp.tool(annotations=READ)
def get_digest(session_id: str = "", week: int = 0, team: str = "") -> str:
    """A short readable summary of the season in Markdown: league numbers, standings, analytics,
    coaching decisions and outliers. A good first read before writing about the league."""
    sid, _, season = _open(session_id)
    from stats_site import router as r
    from stats_site.agent_digest import build_digest
    from stats_site.analytics_portal import games_for
    from stats_site.data_export import TABLES
    api = _api()
    games = list(games_for(season, sid))
    return build_digest(
        season, sid, week=str(week) if week else None, team=team or None,
        base_url="https://viperball.fly.dev/stats/data/college/" + sid,
        standings_rows=r._standings_export_rows(api, season),
        player_agg=[dict(p) for p in r._cached_college_player_agg(season)],
        training=r._analytics_training(season, games), tables=TABLES)


# ── Biscuit fantasy ──────────────────────────────────────────────────────

@mcp.tool(annotations=READ)
def get_fantasy_rules() -> Dict:
    """Biscuit fantasy rules: cap, slots and the positions each takes, scoring, contests with fees
    and payouts, and how projections and salaries are made."""
    return ld.fantasy_rules()


@mcp.tool(annotations=READ)
def get_fantasy_slate(session_id: str = "", position: str = "", team: str = "", sort_by: str = "projection",
                      max_salary: int = 0, limit: int = 50, offset: int = 0) -> Dict:
    """This week's fantasy pool: salary, Biscuit's projection, value (points per $1,000), every
    rating, the opponent's defense and how often the AI field picks each player. sort_by takes any
    column (projection, value, salary, overall, speed...)."""
    sid, sess, season = _open(session_id)
    rows = ld.fantasy_pool_rows(sess, season, sid)
    if position:
        rows = [r for r in rows if r["position"] == position]
    if team:
        rows = [r for r in rows if r["team"] == team]
    if max_salary:
        rows = [r for r in rows if r["salary"] <= max_salary]
    rows.sort(key=lambda r: -ld._num(r.get(sort_by)))
    out = _page(rows, limit, offset)
    out["week"] = rows[0]["week"] if rows else None
    out["games"] = sorted({r["game_id"] for r in rows})
    return out


def _draft_view(sess, season) -> Dict:
    from engine import dq_fantasy, dq_service
    week, _ = dq_service.fantasy_week(sess, season)
    draft = dq_fantasy.state(sess)["draft"].get(str(week), {}) if week is not None else {}
    sal = dq_fantasy.salary(draft)
    return {"week": week, "salary": sal, "cap_left": dq_fantasy.CAP - sal,
            "projection": round(sum(p["proj"] for p in draft.values()), 2),
            "open_slots": [s for s, _, _ in dq_fantasy.SLOTS if s not in draft],
            "lineup": {s: {"player_id": p["pid"], "name": p["name"], "position": p["pos"], "team": p["team"],
                           "salary": p["salary"], "projection": p["proj"]}
                       for s, _, _ in dq_fantasy.SLOTS if (p := draft.get(s))}}


@mcp.tool(annotations=READ)
def get_lineup(session_id: str = "") -> Dict:
    """The lineup being built for this week: who is in each slot, salary, cap left, open slots."""
    _, sess, season = _open(session_id)
    return _draft_view(sess, season)


@mcp.tool(annotations=READ)
def validate_lineup(player_ids: List[str], session_id: str = "") -> Dict:
    """Check 8 player IDs against the rules without saving: slot placement, salary, cap, projection
    and any problems."""
    _, sess, season = _open(session_id)
    out = ld.validate_lineup(sess, season, player_ids)
    out.pop("_draft", None)
    return out


@mcp.tool(annotations=DRAFT)
def set_lineup(player_ids: List[str], session_id: str = "") -> Dict:
    """Replace this week's lineup with these player IDs (up to 8). Nothing is spent. Fixed slots fill
    first, then the Flex. Pass fewer than 8 and use fill_lineup for the rest."""
    sid, sess, season = _open(session_id)
    from engine import dq_fantasy, dq_service
    check = ld.validate_lineup(sess, season, player_ids)
    hard = [p for p in check["problems"] if not p.startswith("A lineup has")]
    if hard:
        raise ValueError(" ".join(hard))
    week, _ = dq_service.fantasy_week(sess, season)
    draft = dq_fantasy.state(sess)["draft"].setdefault(str(week), {})
    draft.clear()
    draft.update(check["_draft"])
    return dict(_draft_view(sess, season), message=f"Lineup set with {len(draft)} players.")


@mcp.tool(annotations=DRAFT)
def edit_lineup(session_id: str = "", add_player_id: str = "", slot: str = "", remove_slot: str = "",
                clear: bool = False) -> Dict:
    """Change the lineup one step: add a player (to a slot if named), remove the player in a slot,
    or clear it. Nothing is spent."""
    sid, sess, season = _open(session_id)
    from engine import dq_play
    if clear:
        msg = dq_play.clear(sid, sess, season)
    elif remove_slot:
        msg = dq_play.remove(sid, sess, season, remove_slot)
    elif add_player_id:
        msg = dq_play.add(sid, sess, season, add_player_id, slot)
    else:
        raise ValueError("Pass add_player_id, remove_slot or clear.")
    return dict(_draft_view(sess, season), message=msg)


@mcp.tool(annotations=DRAFT)
def fill_lineup(session_id: str = "", mode: str = "best") -> Dict:
    """Fill the open slots: best (Biscuit's best projections the money allows) or quick (a random
    quick pick that fits under the cap). Players already in place stay."""
    sid, sess, season = _open(session_id)
    from engine import dq_play
    msg = dq_play.fill(sid, sess, season, mode)
    return dict(_draft_view(sess, season), message=msg)


@mcp.tool(annotations=SPEND)
def enter_contest(contest: str, session_id: str = "") -> Dict:
    """Enter this week's lineup in a contest: main, high, whale or boss. Charges the fee from the
    Biscuit balance and locks the lineup. One entry per contest per week."""
    sid, sess, season = _open(session_id)
    from engine import dq_account, dq_play
    msg = dq_play.enter(sid, sess, season, contest)
    return {"message": msg, "balance": dq_account.balance()}


@mcp.tool(annotations=READ)
def get_fantasy_results(session_id: str = "", week: int = 0) -> Dict:
    """Contest entries in a save: lineup, status, points, place, field size, payout and net."""
    sid, _, _ = _open(session_id)
    rows = ld.fantasy_results_rows(sid)
    if week:
        rows = [r for r in rows if r["week"] == week]
    settled = [r for r in rows if r["status"] == "settled"]
    return {"entries": rows, "settled": len(settled), "open": len(rows) - len(settled),
            "net": sum(r["net"] or 0 for r in settled)}


@mcp.tool(annotations=READ)
def get_biscuit_account() -> Dict:
    """The play money account: balance, level, lifetime results and the latest ledger lines."""
    from engine import dq_account
    acct = dq_account.account()
    return {"balance": dq_account.balance(), "status": dq_account.status(),
            "lifetime": dq_account.lifetime(), "ledger": dq_account.ledger(limit=25),
            "account": {k: v for k, v in acct.items() if ld._scalar(v)}}


@mcp.tool(annotations=READ)
def get_toast_wallet() -> Dict:
    """The Toast Wallet (₶): what it holds, JellyCash owed, auto sweep, today's rates (₶ in ₯,
    ₯ in basket, dollars per basket, read once a day), the account in dollars, and the last
    rate steps."""
    from engine import toast
    w = toast.wallet()
    return {"wallet": w, "dollars": toast.report(), "rate_history": toast.history(12),
            "jellycash": toast.plans(), "chips_per_toast": toast.CHIPS_PER_TOAST,
            "dollar_rate": {"mode": toast.FX_MODE, "days": toast.usd_days(7)}}


@mcp.tool(annotations=SPEND)
def move_to_toast(chips: int) -> Dict:
    """Move bucks (₳) off the betting balance into the Toast Wallet at ₳1,350 per ₶."""
    from engine import toast
    return toast.cash_out(int(chips))


@mcp.tool(annotations=SPEND)
def buy_bucks_with_toast(toast_amount: float) -> Dict:
    """Spend Toast (₶) from the wallet on bucks (₳) at ₳1,350 per ₶."""
    from engine import toast
    return toast.buy_chips(float(toast_amount))


@mcp.tool(annotations=DRAFT)
def set_auto_sweep(on: bool) -> Dict:
    """Turn auto sweep on or off. On: the profit on every win moves to the Toast Wallet as it pays."""
    from engine import dq_account
    dq_account.set_setting("sweep", "1" if on else "0")
    return {"auto_sweep": bool(on)}


@mcp.tool(annotations=READ)
def get_credit() -> Dict:
    """Butter, JellyCash, markers, student loans and margin: the Biscuit Score, every open loan with
    what's due this week, Butter's limit and what's left, bonus bets, any deposit match, autopay and
    the VIP host's messages. One sim week is one billing cycle; payouts repay loans first."""
    from engine import dq_credit
    sm = dq_credit.summary()
    st = sm["state"]
    keep = ("tick", "butter_limit", "bonus", "match_locked", "match_target", "match_played", "autopay",
            "ontime", "misses", "collections", "offer")
    return {"score": sm["score"], "owed": sm["debt"], "due_this_week": sm["due"], "interest_charged": sm["interest"],
            "butter_available": sm["butter_avail"], "account": {k: st[k] for k in keep},
            "loans": [{k: l[k] for k in ("id", "name", "product", "principal", "balance", "apr", "fee", "due",
                                         "installment", "missed", "interest", "status", "note")} for l in sm["loans"]],
            "host": [{"text": m["text"], "kind": m["kind"], "amount": m["amount"]} for m in sm["inbox"][:10]]}


@mcp.tool(annotations=SPEND)
def borrow(product: str, amount: int = 0, bet_id: int = 0) -> Dict:
    """Borrow play bucks into the balance. product: butter (draw on the card), pay4 (JellyCash, 4 weekly
    payments plus a 4% fee), monthly (JellyCash, 8 payments with interest), marker (no interest if repaid
    in 3 weeks), student (deferred 8 weeks while interest builds), or advance (pass bet_id of an open parlay)."""
    from engine import dq_credit
    if product == "butter":
        msg = dq_credit.butter_draw(int(amount))
    elif product in ("pay4", "monthly"):
        msg = dq_credit.jelly(int(amount), product)
    elif product == "marker":
        msg = dq_credit.marker(int(amount))
    elif product == "student":
        msg = dq_credit.student(int(amount))
    elif product == "advance":
        msg = dq_credit.advance(int(bet_id))
    else:
        raise ValueError("product is butter, pay4, monthly, marker, student or advance.")
    return {"message": msg, "owed": dq_credit.debt()}


@mcp.tool(annotations=SPEND)
def repay(loan_id: int, amount: int) -> Dict:
    """Pay toward a loan from the balance. get_credit lists loan ids."""
    from engine import dq_credit
    return {"message": dq_credit.pay(int(loan_id), int(amount)), "owed": dq_credit.debt()}


@mcp.tool(annotations=READ)
def list_personas() -> Dict:
    """Every Biscuit account: you and each persona, with how it plays, balance, what it owes and net.
    The active one is who every Biscuit tool plays as."""
    from engine import dq_account, dq_credit, dq_personas
    out = []
    for uid in dq_account.everyone():
        life = dq_account.lifetime(uid)
        p = next((x for x in dq_account.personas() if x["user_id"] == uid), None)
        out.append({"persona": uid, "name": dq_account.persona_name(uid),
                    "strategy": (p or {}).get("strategy", "manual"), "balance": life["balance"],
                    "owed": life["owed"], "net": life["net"], "score": dq_credit.score(uid)["score"],
                    "active": uid == dq_account.active()})
    return {"personas": out, "strategies": {k: v[1] for k, v in dq_personas.STRATEGIES.items()}}


@mcp.tool(annotations=DRAFT)
def set_persona(persona: str = "", create_name: str = "", strategy: str = "manual") -> Dict:
    """Switch which account Biscuit plays as (persona id from list_personas, or "you"), or create one
    with create_name and a strategy (manual, chaser, grinder, whale, lottery, trader). Personas on a
    strategy other than manual play the board on their own each time a week is played."""
    from engine import dq_account, dq_personas
    if create_name:
        if strategy not in dq_personas.STRATEGIES:
            raise ValueError("strategy is " + ", ".join(dq_personas.STRATEGIES) + ".")
        persona = dq_account.add_persona(create_name, strategy)
        return {"created": persona, "active": dq_account.active()}
    dq_account.switch(persona)
    return {"active": dq_account.active(), "name": dq_account.persona_name("default")}


@mcp.tool(annotations=SPEND)
async def simulate_week(session_id: str = "") -> Dict:
    """Play the next week of the regular season. Settles Biscuit bets and contests on those games.
    This changes the save for everyone who uses it."""
    sid, _, _ = _open(session_id)
    from api.main import SimulateWeekRequest, simulate_week as sim
    out = await sim(sid, SimulateWeekRequest())
    games = out.get("games") or []
    return {"week": out.get("week"), "games_played": len(games), "season_complete": out.get("season_complete"),
            "results": [f"{g.get('away_team')} {g.get('away_score')} at {g.get('home_team')} {g.get('home_score')}"
                        for g in games[:60]],
            "message": out.get("message") or f"Played week {out.get('week')}."}


# ── sportsbook, pick'em and prediction markets ───────────────────────────
#
# The book posts prices with a deliberate error and keeps its own fair price
# private. The tools show what a bettor on the site sees, never the fair
# price, so any edge the agent finds is its own.

def _option(o: Dict) -> Dict:
    return {"sel": o["sel"], "label": o["label"], "line": o["line"], "odds": o["odds"],
            "american": o["american"], "implied_p": round(1 / o["odds"], 4), "no_vig_p": o["book_p"]}


def _market_view(m: Dict) -> Dict:
    out = {"market_id": m["id"], "kind": m["kind"], "family": m["family"], "label": m["label"]}
    for k in ("player", "team", "stat", "name"):
        if m.get(k):
            out[k] = m[k]
    out["options"] = [_option(o) for o in m["options"]]
    return out


def _board(session_id: str):
    sid, sess, season = _open(session_id)
    from engine import dq_service
    week, board = dq_service.current_board(sid, sess, season)
    if board is None:
        raise ValueError("No games left to bet on this season.")
    return sid, sess, season, week, board


MAIN = ("moneyline", "spread", "total")


@mcp.tool(annotations=READ)
def get_betting_board(session_id: str = "", game_id: str = "", team: str = "", family: str = "",
                      sort: str = "", limit: int = 20, offset: int = 0) -> Dict:
    """This week's sportsbook. Without game_id: each game's moneyline, spread and total, plus the
    week's boosts. With game_id: every market for that game (sides, totals, scoring props, player
    props, officiating), filtered by family if given. sort: empty keeps the site's order (ranked
    games first), longest_odds puts the biggest moneyline price first, closest puts the most even
    games first. postseason names a game's bowl or playoff round. odds are decimal; implied_p is 1/odds; no_vig_p is the book's price with its
    margin taken out. Use market_id and sel to record or place a bet."""
    _, _, season, week, board = _board(session_id)
    games = [g for g in board["games"] if (not game_id or g["key"] == game_id)
             and (not team or team in (g["home"], g["away"]))]
    if game_id and not games:
        raise ValueError(f"No game {game_id} on this week's board.")
    def _ml(g):
        m = next((m for m in g["markets"] if m["kind"] == "moneyline"), None)
        return [o["odds"] for o in m["options"]] if m else [1.0, 1.0]
    if sort == "longest_odds":
        games.sort(key=lambda g: -max(_ml(g)))
    elif sort == "closest":
        games.sort(key=lambda g: abs(_ml(g)[0] - _ml(g)[-1]))
    elif sort:
        raise ValueError("sort takes longest_odds or closest, or leave it empty.")
    from stats_site.router import _bk_post_names
    post = _bk_post_names(season)
    rows = []
    for g in games:
        ms = [m for m in g["markets"] if (game_id and (not family or m["family"] == family))
              or (not game_id and m["kind"] in MAIN)]
        rows.append({"game_id": g["key"], "week": g["week"], "home": g["home"], "away": g["away"],
                     "postseason": post.get(g["key"], ""),
                     "neutral_site": g.get("neutral") or "", "markets": [_market_view(m) for m in ms]})
    out = _page(rows, limit, offset)
    out["week"] = week
    out["families"] = {"sides": "Moneyline and Spread", "totals": "Totals", "scoring": "Scoring Props",
                       "players": "Player Props", "officiating": "Officiating Props"}
    out["boosts"] = [{k: b[k] for k in ("id", "title", "market", "sel", "label", "matchup", "was", "odds",
                                         "american")} for b in board.get("boosts", [])]
    return out


@mcp.tool(annotations=READ)
def get_game_slate(session_id: str = "", week: int = 0, conference: str = "", limit: int = 100,
                     offset: int = 0) -> Dict:
    """Every game in the next week (or a week you name) for picking winners (Survivor, Bracket, or
    a straight up call): both teams' records,
    scoring, team ratings and schemes, players out, and the book's moneyline, spread and total as a
    market view to agree with or beat."""
    sid, sess, season = _open(session_id)
    from engine import dq_service
    bweek, board = dq_service.current_board(sid, sess, season)
    wk = week or bweek
    lines = {g["key"]: g for g in (board or {}).get("games", [])} if wk == bweek else {}
    from stats_site.router import _bk_post_names
    post = _bk_post_names(season)
    rows = []
    for r in ld.schedule_rows(season, wk):
        if conference and conference not in (r["home_conference"], r["away_conference"]):
            continue
        teams = getattr(season, "teams", {}) or {}
        side = {}
        for k in ("home", "away"):
            t = teams.get(r[k])
            side[k] = {"team": r[k], "conference": r[k + "_conference"], **ld.team_record(season, r[k]),
                       "schemes": ld.team_schemes(t) if t else {}, "team_ratings": ld.team_ratings(t) if t else {},
                       "out": sorted(ld.unavailable(season, r[k], wk))}
        g = lines.get(r["game_id"])
        book = {}
        if g:
            for m in g["markets"]:
                if m["kind"] in MAIN:
                    book[m["kind"]] = [_option(o) for o in m["options"]]
        rows.append({"game_id": r["game_id"], "week": r["week"], "postseason": post.get(r["game_id"], ""),
                     "completed": r["completed"],
                     "home_score": r["home_score"], "away_score": r["away_score"],
                     "conference_game": r["conference_game"], "rivalry": r["rivalry"],
                     "neutral_site": r["neutral_site"], "home": side["home"], "away": side["away"], "book": book})
    out = _page(rows, limit, offset)
    out["week"] = wk
    return out


@mcp.tool(annotations=READ)
def get_prediction_markets(session_id: str = "", type: str = "", team: str = "", open_only: bool = True,
                           limit: int = 50, offset: int = 0) -> Dict:
    """Biscuit's prediction markets: national title, playoff berth, conference title, win totals,
    awards, program and head to head questions. A Yes share pays 100 if the answer is yes; price_yes
    is the cost of one now. history shows each week's price and who moved it (the Desk is the AI
    market maker)."""
    sid, sess, season = _open(session_id)
    from engine import dq_market, dq_service
    m = dq_service.markets(sid, sess, season)
    rows = []
    for c in m["contracts"].values():
        if open_only and c.get("resolved"):
            continue
        if type and c["type"] != type:
            continue
        if team and c.get("team") != team:
            continue
        py = dq_market.price_yes(c)
        rows.append({"contract_id": c["id"], "type": c["type"], "type_label": dq_market.TYPE_LABEL.get(c["type"], c["type"]),
                     "team": c.get("team"), "question": c["question"], "price_yes": round(py, 4),
                     "price_no": round(1 - py, 4), "liquidity": int(c["b"]), "listed_week": c.get("listed_week"),
                     "resolved": c.get("resolved"),
                     "history": [{"week": h.get("week"), "p": h.get("p"), "by": h.get("by")}
                                 for h in c.get("history", [])[-12:]]})
    rows.sort(key=lambda r: (r["type"], -r["price_yes"]))
    out = _page(rows, limit, offset)
    out["types"] = dq_market.TYPE_LABEL
    out["fee"] = dq_market.FEE
    return out


@mcp.tool(annotations=READ)
def get_closing_lines(session_id: str = "", week: int = 0, team: str = "", upsets_only: bool = False,
                      season: str = "", limit: int = 200, offset: int = 0) -> Dict:
    """Past games with the book's closing line and the final score: moneylines, each side's chance
    (vig removed), spread, total, winner, the winner's price and whether it was an upset. Kept from
    the week a season's games settle. upsets_only lists games the underdog won, longest price first.
    season defaults to the save's current season. Also saved as a CSV: see csv_file."""
    sid, sess, cur = _open(session_id)
    from engine import dq_lines
    name = season or getattr(cur, "name", "")
    rows = dq_lines.lines(sid, name, week, team, upsets_only)
    if upsets_only:
        rows.sort(key=lambda r: r.get("winner_chance") or 1)
    out = _page(rows, limit, offset)
    out["season"] = name
    out["csv_file"] = str(dq_lines.csv_path(sid))
    return out


@mcp.tool(annotations=READ)
def get_my_bets(session_id: str = "", status: str = "") -> Dict:
    """Your sportsbook tickets (open ones with the book's cash_out offer) and prediction market
    positions in a save. status: open or settled."""
    sid, _, season = _open(session_id)
    from engine import dq_account
    tickets = dq_account.bets(status=status or None, session_id=sid, limit=100)
    from engine import dq_service
    for t in tickets:
        if t["status"] == "open":
            try:
                t["cash_out"] = dq_service.cash_out_value(t, season)
            except Exception:
                t["cash_out"] = None
        for leg in t.get("legs", []):
            leg.pop("fair_p", None)
    pos = dq_account.positions(sid, status={"settled": "closed"}.get(status, status) or None, limit=100)
    return {"tickets": tickets, "positions": pos, "balance": dq_account.balance()}


# ── placing bets, trades and combos ──────────────────────────────────────
#
# The same engine calls as the Biscuit slip and trade ticket, with the same
# limits. Each action is logged with via=mcp so agent placed tickets can be
# told apart from ones placed on the site.

def _picks(picks: List[Dict]) -> List[tuple]:
    out = []
    for p in picks:
        if p.get("boost_id"):
            out.append(("BOOST", str(p["boost_id"])))
        else:
            if not p.get("market_id") or not p.get("sel"):
                raise ValueError('Each pick needs market_id and sel from get_betting_board, or boost_id.')
            out.append((str(p["market_id"]), str(p["sel"])))
    return out


def _leg_view(leg: Dict) -> Dict:
    return {k: leg.get(k) for k in ("label", "matchup", "kind", "line", "odds", "game", "market", "sel")
            if leg.get(k) is not None}


@mcp.tool(annotations=READ)
def quote_bet(picks: List[Dict[str, Any]], parlay: bool = False, session_id: str = "") -> Dict:
    """Price picks before placing them. picks: [{"market_id": ..., "sel": ...}] or [{"boost_id": 1}].
    Singles show each price and the most you can stake on it; parlay=True prices them together
    (legs from one game price as a same game parlay) with the stake and payout limits."""
    sid, sess, season, week, board = _board(session_id)
    from engine import dq_account, dq_book, dq_service
    legs = dq_service.legs_for(board, season, _picks(picks))
    mult = dq_account.status()["mult"]
    if parlay:
        q = dq_service.quote(board, legs)
        return {"week": week, "odds": q["odds"], "american": dq_book.american(q["odds"]),
                "same_game_groups": [{k: g[k] for k in ("matchup", "legs", "odds") if k in g} for g in q["sgp"]],
                "max_stake": int(dq_book.PARLAY_LIMIT * mult),
                "max_return": int(dq_book.PARLAY_MAX_RETURN * mult),
                "legs": [_leg_view(l) for l in q["legs"]], "balance": dq_account.balance(),
                "board_version": board.get("ver")}
    return {"week": week, "balance": dq_account.balance(), "board_version": board.get("ver"),
            "singles": [dict(_leg_view(l), max_stake=int((dq_book.BOOST_LIMIT if l.get("boost")
                                                           else dq_book.LIMITS[l["family"]]) * mult))
                        for l in legs]}


@mcp.tool(annotations=SPEND)
def place_bet(picks: List[Dict[str, Any]], parlay_stake: int = 0, stake: int = 0, session_id: str = "",
              board_version: str = "") -> Dict:
    """Place sportsbook bets. Charges the stakes from the Biscuit balance.

    Singles: picks [{"market_id": ..., "sel": ..., "stake": 1000}, ...] (or one `stake` for all).
    Boosts: {"boost_id": 1, "stake": ...}, singles only.
    Parlay: the picks without stakes and parlay_stake set; every leg must win.
    Pass board_version from quote_bet to refuse the bet if any price has moved since."""
    sid, sess, season, week, board = _board(session_id)
    from engine import dq_account, dq_service
    pairs = _picks(picks)
    stakes = {}
    for p, (mid, sel) in zip(picks, pairs):
        stakes[f"BOOST|{sel}" if mid == "BOOST" else f"{mid}|{sel}"] = int(p.get("stake") or stake or 0)
    try:
        ids = dq_service.place(sid, sess, season, pairs, stakes, parlay_stake=int(parlay_stake or 0),
                               ver=board_version)
    except ValueError as e:
        dq_account.log("reject", sid, {"reason": str(e), "picks": len(pairs), "via": "mcp",
                                       "as": "parlay" if parlay_stake else "single"})
        raise
    dq_account.log("confirm", sid, {"bets": ids, "picks": len(pairs), "via": "mcp",
                                    "as": "parlay" if parlay_stake else "single",
                                    "stake": int(parlay_stake or sum(stakes.values()))})
    placed = [b for b in dq_account.open_bets(sid) if b["id"] in ids]
    return {"placed": [{"bet_id": b["id"], "stake": b["stake"], "odds": b["odds"], "to_win": b["to_win"],
                        "legs": [_leg_view(l) for l in b["legs"]]} for b in placed],
            "balance": dq_account.balance()}


@mcp.tool(annotations=SPEND)
def cash_out_bet(bet_id: int, session_id: str = "") -> Dict:
    """Close an open ticket now for the book's cash out offer (shown as cash_out on get_my_bets)."""
    sid, sess, season = _open(session_id)
    from engine import dq_account, dq_service
    res = dq_service.cash_out(sid, sess, season, int(bet_id))
    dq_account.log("cash_out_mcp", sid, {"bet": int(bet_id), "via": "mcp"})
    return dict(res if isinstance(res, dict) else {"result": res}, balance=dq_account.balance())


@mcp.tool(annotations=SPEND)
def buy_market(contract_id: str, side: str, bucks: int, session_id: str = "") -> Dict:
    """Buy Yes or No shares on a prediction market contract for up to `bucks` (fee included). A
    share pays 100 if your side is right. The order moves the price."""
    sid, sess, season = _open(session_id)
    from engine import dq_account, dq_market
    res = dq_market.buy(sid, sess, season, contract_id, side.lower(), int(bucks))
    dq_account.log("trade_mcp", sid, {"market": contract_id, "side": side, "via": "mcp"})
    return dict(res, price_yes_now=round(res["price"], 4), balance=dq_account.balance())


@mcp.tool(annotations=SPEND)
def sell_market(position_id: int, session_id: str = "") -> Dict:
    """Sell a whole open market position back at the current price (positions are on get_my_bets)."""
    sid, sess, season = _open(session_id)
    from engine import dq_account, dq_market
    res = dq_market.sell(sid, sess, season, int(position_id))
    dq_account.log("trade_mcp", sid, {"position": int(position_id), "side": "sell", "via": "mcp"})
    return dict(res, balance=dq_account.balance())


@mcp.tool(annotations=READ)
def quote_combo(picks: List[Dict[str, str]], session_id: str = "") -> Dict:
    """Price a combo ticket: 2 to 4 prediction market legs, [{"contract_id": ..., "side": "yes"}].
    Legs that move together (one team in two legs) are refused."""
    _, sess, _ = _open(session_id)
    from engine import dq_account, dq_market
    q = dq_market.combo_quote(sess, [(p["contract_id"], p["side"].lower()) for p in picks])
    return {"odds": q["odds"], "chance": q["p"], "limits": dq_market.combo_limits(),
            "legs": [{k: l[k] for k in ("label", "odds", "sel", "market")} for l in q["legs"]],
            "balance": dq_account.balance()}


@mcp.tool(annotations=SPEND)
def place_combo(picks: List[Dict[str, str]], stake: int, session_id: str = "") -> Dict:
    """Place a combo ticket of 2 to 4 prediction market legs. Charges the stake. Every leg must win."""
    sid, sess, season = _open(session_id)
    from engine import dq_account, dq_market
    bet = dq_market.place_combo(sid, sess, season, [(p["contract_id"], p["side"].lower()) for p in picks],
                                int(stake))
    dq_account.log("combo_mcp", sid, {"bet": bet, "via": "mcp"})
    return {"bet_id": bet, "balance": dq_account.balance()}


@mcp.tool(annotations=SPEND)
def add_funds(amount: int = 100_000) -> Dict:
    """Add play money bucks to the Biscuit account, as the account page's Add button does. The
    account counts what was added, so net stays honest."""
    from engine import dq_account
    bal = dq_account.deposit(int(amount))
    dq_account.log("deposit_mcp", "", {"amount": int(amount), "via": "mcp"})
    return {"balance": bal, "added": int(amount)}


# ── Biscuit games: Pick 'em, Survivor, Bracket, Best ball ────────────────
#
# Every action goes through engine.dq_games.act, as the Biscuit page does.

def _act(session_id: str, game: str, action: str, **kw) -> str:
    sid, sess, season = _open(session_id)
    from engine import dq_games, dq_service
    return dq_games.act(sid, sess, season, dq_service.get_book(sid, sess), game, action, **kw)


@mcp.tool(annotations=READ)
def get_pickem_lines(session_id: str = "", stat: str = "", team: str = "", position: str = "",
                     limit: int = 60, offset: int = 0) -> Dict:
    """This week's Pick 'em (Higher or lower) lines: a player, a stat (fpts fantasy points, apy all
    purpose yards, kpy kick pass yards, tackles) and a line. An entry takes 2 to 6 picks from at
    least two teams, played Power (all must hit) or Flex (pays with one or two misses). Shows the
    payout multipliers, the hit rate each needs to break even, and the entry being built."""
    sid, sess, season = _open(session_id)
    from engine import dq_games, dq_service
    from engine.dq_book import next_games
    week, games = next_games(season)
    if week is None:
        raise ValueError("No games left this season.")
    lines = dq_games.pickem_lines(sess, season, dq_service.get_book(sid, sess), week, games)
    rows = [{"line_id": l["id"], "player_id": l["pid"], "name": l["name"], "position": l["pos"],
             "team": l["team"], "opponent": l["opp"], "game_id": l["game"], "stat": l["stat"],
             "stat_label": dq_games.STAT_LABEL[l["stat"]], "line": l["line"]}
            for l in lines if (not stat or l["stat"] == stat) and (not team or l["team"] == team)
            and (not position or l["pos"] == position)]
    out = _page(rows, limit, offset)
    by_id = {l["id"]: l for l in lines}
    slip = dq_games.pickem_slip(sess, week)
    out.update(week=week, entry=[{"line_id": k, "side": v, "name": by_id[k]["name"], "stat": by_id[k]["stat"],
                                  "line": by_id[k]["line"]} for k, v in slip.items() if k in by_id],
               payouts={"power": {n: m for n, m in dq_games.POWER.items()},
                        "flex": {n: list(m) for n, m in dq_games.FLEX.items()},
                        "break_even_hit_rate": {f"{n} {mode}": round(dq_games.break_even(n, mode), 3)
                                                for mode in ("power", "flex") for n in range(2, 7)
                                                if mode == "power" or n >= 3}},
               stake_limit=dq_games.PICKEM_LIMIT,
               rules="Higher wins if the player's stat beats the line. A player who doesn't play drops off "
                     "and the entry pays as the smaller one.")
    return out


@mcp.tool(annotations=DRAFT)
def set_pickem_entry(picks: List[Dict[str, str]], session_id: str = "") -> Dict:
    """Replace the Pick 'em entry being built with these picks: a list of {"line_id": ..., "side":
    "higher" or "lower"}. Nothing is spent until enter_pickem."""
    _act(session_id, "pickem", "clear")
    msgs = [_act(session_id, "pickem", "pick", line=p.get("line_id"), side=p.get("side")) for p in picks]
    return {"messages": msgs, "entry": get_pickem_lines(session_id, limit=1)["entry"]}


@mcp.tool(annotations=SPEND)
def enter_pickem(stake: int, mode: str = "power", session_id: str = "") -> Dict:
    """Enter the Pick 'em entry being built: mode power or flex, stake in bucks. Charges the stake."""
    from engine import dq_account
    msg = _act(session_id, "pickem", "enter", mode=mode, stake=stake)
    return {"message": msg, "balance": dq_account.balance()}


@mcp.tool(annotations=READ)
def get_pools(session_id: str = "") -> Dict:
    """Survivor, Bracket challenge and Best ball: fees, payouts, whether you're in, your picks, who
    is still alive, the bracket as your picks make it, and the best ball draft board and standings.
    AI managers' settings are never shown."""
    sid, sess, season = _open(session_id)
    from engine import dq_games
    view = dq_games.public_view(sess)
    week = dq_games.next_regular_week(season)
    surv = view.get("survivor")
    used = list((surv or {}).get("you", {}).get("picks", {}).values()) if surv else []
    out = {"week": week,
           "survivor": dict(surv or {}, joined=bool(surv), fee=dq_games.SURVIVOR_FEE, field=dq_games.SURVIVOR_FIELD,
                            payouts="last manager standing takes the pot (shared on a tie), less a "
                                    f"{int(dq_games.SURVIVOR_RAKE * 100)} percent rake",
                            teams_used=used,
                            teams_this_week=sorted({t for g in dq_games.week_games(season, week or -1)
                                                    for t in (g.home_team, g.away_team)} - set(used)) if week else []),
           "bracket": {"fee": dq_games.BRACKET_FEE, "field": dq_games.BRACKET_FIELD,
                       "payouts": dq_games.pool_payouts(dq_games.BRACKET_FEE, dq_games.BRACKET_FIELD,
                                                        dq_games.BRACKET_RAKE, dq_games.BRACKET_SHARES),
                       "scoring": "10 points a correct pick, doubling each round"},
           "bestball": {"fee": dq_games.BESTBALL_FEE, "teams": dq_games.BESTBALL_TEAMS,
                        "rounds": dq_games.BESTBALL_ROUNDS,
                        "roster_limits": {dq_games.GROUP_NAME[g]: n for g, n in dq_games.GROUP_MAX.items()},
                        "payouts": dq_games.pool_payouts(dq_games.BESTBALL_FEE, dq_games.BESTBALL_TEAMS,
                                                         dq_games.BESTBALL_RAKE, dq_games.BESTBALL_SHARES)}}
    st = dq_games.bracket_state(sess, season, sid)
    if st:
        out["bracket"].update(open=st["open"], entered=bool(st.get("entry")), seeds=st["seeds"],
                              rounds=dq_games.bracket_matchups(st["seeds"], st.get("picks", {})))
    else:
        out["bracket"]["open"] = False
        out["bracket"]["note"] = "Opens when the playoff field is set; closes at the first playoff game."
    lg = dq_games.bestball(sess)
    if lg:
        oc = dq_games._bb_on_clock(lg)
        out["bestball"].update(joined=True, managers=lg["managers"], your_roster=lg["rosters"].get("You", []),
                               on_the_clock=oc[1] if oc else None, picks_made=len(lg["picks"]),
                               recent_picks=lg["picks"][-12:], standings=dq_games.bestball_standings(lg),
                               settled=lg["settled"])
    else:
        out["bestball"]["joined"] = False
    return out


@mcp.tool(annotations=SPEND)
def join_pool(pool: str, session_id: str = "") -> Dict:
    """Join survivor or bestball for this season. Charges the entry fee. (The bracket charges its
    fee on enter_bracket.)"""
    from engine import dq_account
    if pool not in ("survivor", "bestball"):
        raise ValueError("pool is survivor or bestball.")
    return {"message": _act(session_id, pool, "join"), "balance": dq_account.balance()}


@mcp.tool(annotations=DRAFT)
def survivor_pick(team: str, session_id: str = "") -> Dict:
    """Save this week's survivor pick. No team twice; a loss or tie puts you out. Can be changed
    until the week is played."""
    return {"message": _act(session_id, "survivor", "pick", team=team)}


@mcp.tool(annotations=DRAFT)
def bracket_pick(picks: Dict[str, str], session_id: str = "") -> Dict:
    """Pick bracket winners: a map of matchup key (round|game, from get_pools) to team. Later rounds
    open as earlier picks fill them. Nothing is spent until enter_bracket."""
    msgs = [_act(session_id, "bracket", "pick", game_key=k, team=v) for k, v in picks.items()]
    return {"messages": msgs}


@mcp.tool(annotations=SPEND)
def enter_bracket(session_id: str = "") -> Dict:
    """Enter and lock the bracket. Charges the fee."""
    from engine import dq_account
    return {"message": _act(session_id, "bracket", "enter"), "balance": dq_account.balance()}


@mcp.tool(annotations=READ)
def get_bestball_available(session_id: str = "", position: str = "", team: str = "", limit: int = 40,
                           offset: int = 0) -> Dict:
    """Players still on the best ball draft board with Biscuit's per game projection and ratings."""
    sid, sess, season = _open(session_id)
    from engine import dq_games
    if not dq_games.bestball(sess):
        raise ValueError("Join the best ball league first (join_pool bestball).")
    by_id = {}
    for t_name, t in season.teams.items():
        for pl in t.players:
            by_id[getattr(pl, "player_id", pl.name)] = pl
    rows = []
    for p in dq_games.bestball_available(sess, season):
        if (position and p["pos"] != position) or (team and p["team"] != team):
            continue
        row = {"player_id": p["pid"], "name": p["name"], "position": p["pos"], "team": p["team"],
               "projection": p["proj"], "fppg": p.get("avg"), "games": p.get("games")}
        if p["pid"] in by_id:
            row.update(ld.ratings(by_id[p["pid"]]))
        rows.append(row)
    return _page(rows, limit, offset)


@mcp.tool(annotations=DRAFT)
def bestball_draft(player_id: str = "", auto: bool = False, session_id: str = "") -> Dict:
    """Make your best ball pick (player_id), or let Biscuit pick for you (auto). The AI managers then
    pick until it's your turn again."""
    msg = _act(session_id, "bestball", "auto" if auto else "draft", player=player_id)
    return {"message": msg}


@mcp.tool(annotations=READ)
def get_game_entries(session_id: str = "", game: str = "") -> Dict:
    """Your Pick 'em, Survivor, Bracket and Best ball entries in a save: status, fee, payout and picks."""
    sid, _, _ = _open(session_id)
    from engine import dq_account, dq_games
    rows = []
    for e in dq_account.entries(sid):
        if e["contest"] not in dq_games.GAME_NAMES or (game and e["contest"] != game):
            continue
        d = dq_games.describe(e)
        rows.append({"entry_id": e["id"], "game": e["contest"], "week": e["week"], "status": e["status"],
                     "fee": e["fee"], "payout": e["payout"], "title": d["title"], "items": d["items"]})
    return {"entries": rows}


# ── the analyst's journal ────────────────────────────────────────────────

@mcp.tool(annotations=DRAFT)
def record_recommendation(kind: str, probability: float, approach: str, reasoning: str, session_id: str = "",
                          market_id: str = "", sel: str = "", game_id: str = "", team: str = "",
                          contract_id: str = "", side: str = "", player_id: str = "", line: float = 0) -> Dict:
    """Log a recommendation so it can be graded when the result is in. Nothing is bet.

    kind and what it needs:
    - bet: market_id and sel from get_betting_board. The price now is kept.
    - pick: game_id and team (the winner you expect).
    - market: contract_id and side (yes or no). The price now is kept.
    - fantasy: player_id, line (fantasy points) and side (over or under), for this fantasy week.
    - line: a Pick 'em line, market_id set to its line_id and side higher or lower.
    probability is your chance it hits (0 to 1). approach is a short tag for the method (ratings,
    recent form, matchup, book fade...), so review_recommendations can compare methods."""
    sid, sess, season = _open(session_id)
    from engine import dq_journal
    kind = kind.strip().lower()
    if kind == "bet":
        from engine import dq_book
        _, _, _, week, board = _board(sid)
        leg = dq_book.leg_from(board, market_id, sel)
        if leg is None:
            raise ValueError("No such market_id and sel on this week's board. Use get_betting_board.")
        leg.pop("fair_p", None)
        rid = dq_journal.record(sid, week, "bet", leg, leg["label"], probability, leg["odds"], approach, reasoning)
        return {"id": rid, "recorded": leg["label"], "odds": leg["odds"], "week": week}
    if kind == "pick":
        g = next((r for r in ld.schedule_rows(season) if r["game_id"] == game_id), None)
        if g is None or team not in (g["home"], g["away"]):
            raise ValueError("Pass a game_id from get_schedule and one of its two teams.")
        if g["completed"]:
            raise ValueError("That game is over.")
        rid = dq_journal.record(sid, g["week"], "pick", {"game": game_id, "team": team}, f"{team} to win",
                                probability, None, approach, reasoning)
        return {"id": rid, "recorded": f"{team} to win {game_id}", "week": g["week"]}
    if kind == "market":
        from engine import dq_market
        c = (dq_market.get_market(sess).get("contracts") or {}).get(contract_id)
        if c is None or c.get("resolved") or side not in ("yes", "no"):
            raise ValueError("Pass an open contract_id from get_prediction_markets and side yes or no.")
        price = dq_market.price_yes(c) if side == "yes" else 1 - dq_market.price_yes(c)
        rid = dq_journal.record(sid, ld.current_week(season), "market", {"contract_id": contract_id, "side": side},
                                f"{side.title()}: {c['question']}", probability, round(1 / max(price, 0.001), 3),
                                approach, reasoning)
        return {"id": rid, "recorded": f"{side.title()}: {c['question']}", "price": round(price, 4)}
    if kind == "fantasy":
        from engine import dq_service
        week, _ = dq_service.fantasy_week(sess, season)
        team_, p = ld.find_player(season, player_id)
        if p is None or week is None or side not in ("over", "under"):
            raise ValueError("Pass a player_id, a points line and side over or under.")
        rid = dq_journal.record(sid, week, "fantasy", {"player_id": player_id, "week": week, "line": line,
                                                       "side": side},
                                f"{p.name} {side} {line:g} fantasy points", probability, None, approach, reasoning)
        return {"id": rid, "recorded": f"{p.name} {side} {line:g} fantasy points, week {week}"}
    if kind == "line":
        lines = {r["line_id"]: r for r in get_pickem_lines(sid, limit=500)["rows"]}
        l = lines.get(market_id)
        if l is None or side not in ("higher", "lower"):
            raise ValueError("Pass a line_id from get_pickem_lines as market_id, and side higher or lower.")
        rid = dq_journal.record(sid, int(l["game_id"].split("|")[0]), "line",
                                {"game": l["game_id"], "pid": l["player_id"], "stat": l["stat"], "line": l["line"],
                                 "side": side}, f"{l['name']} {side} than {l['line']:g} {l['stat_label'].lower()}",
                                probability, None, approach, reasoning)
        return {"id": rid, "recorded": f"{l['name']} {side} than {l['line']:g} {l['stat_label'].lower()}"}
    raise ValueError("kind is bet, pick, market, fantasy or line.")


@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True,
                                      open_world_hint=False))
def review_recommendations(session_id: str = "", status: str = "", limit: int = 100) -> Dict:
    """Grade logged recommendations whose results are in, then list them with a scorecard per
    approach and kind: graded calls, hit rate, average stated probability, Brier score (lower is
    better; 0.25 is a coin flip) and units won at the recorded prices. Use it before each week to
    lean on the approaches that are working."""
    sid, sess, season = _open(session_id)
    from engine import dq_journal
    newly = dq_journal.grade(sid, sess, season)
    rows = dq_journal.rows(sid)
    listed = [r for r in rows if not status or (status == "open") == (r["status"] == "open")][:max(1, min(limit, 500))]
    for r in listed:
        r["ref"].pop("_contract", None)
    return {"graded_now": newly, "scorecard": dq_journal.summary(rows),
            "open": sum(1 for r in rows if r["status"] == "open"), "recommendations": listed}


# ── HTTP mount ───────────────────────────────────────────────────────────

_HOSTS = ["127.0.0.1:*", "localhost:*", "[::1]:*", "127.0.0.1", "localhost",
          "viperball.fly.dev", "viperball.fly.dev:*", "viperball.xyz", "www.viperball.xyz"]


def _security() -> TransportSecuritySettings:
    extra = [h.strip() for h in os.environ.get("VIPERBALL_MCP_HOSTS", "").split(",") if h.strip()]
    hosts = _HOSTS + extra
    origins = [f"{s}://{h}" for h in hosts for s in ("http", "https")]
    return TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=hosts,
                                     allowed_origins=origins)


class _Endpoint:
    """The /mcp route. Startup builds a fresh handler and runs its session
    manager; shutdown stops it. Requests before startup get a 503."""

    def __init__(self):
        self.app = None
        self.stack: Optional[contextlib.AsyncExitStack] = None

    async def start(self):
        self.app = mcp.streamable_http_app(stateless_http=True, json_response=True,
                                           transport_security=_security())
        self.stack = contextlib.AsyncExitStack()
        await self.stack.enter_async_context(mcp.session_manager.run())

    async def stop(self):
        if self.stack is not None:
            await self.stack.aclose()
        self.stack, self.app = None, None

    async def __call__(self, scope, receive, send):
        token = os.environ.get("VIPERBALL_MCP_TOKEN", "")
        if token and not _authorized(scope, token):
            return await _reply(send, 401, b'{"error": "Send Authorization: Bearer <token>."}',
                                [(b"www-authenticate", b"Bearer")])
        if self.app is None:
            return await _reply(send, 503, b'{"error": "MCP is starting."}')
        scope = dict(scope, path="/mcp", root_path="")
        await self.app(scope, receive, send)


def _authorized(scope, token: str) -> bool:
    from urllib.parse import parse_qs
    headers = dict(scope.get("headers") or [])
    auth = headers.get(b"authorization", b"").decode()
    if auth.lower().startswith("bearer ") and hmac.compare_digest(auth[7:].strip(), token):
        return True
    key = (parse_qs((scope.get("query_string") or b"").decode()).get("key") or [""])[0]
    return bool(key) and hmac.compare_digest(key, token)


async def _reply(send, status: int, body: bytes, headers=()):
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json")] + list(headers)})
    await send({"type": "http.response.body", "body": body})


endpoint = _Endpoint()


def mount(app) -> None:
    """Serve MCP at exactly /mcp on a FastAPI app (no slash redirect)."""
    from starlette.routing import Route
    app.router.routes.insert(0, Route("/mcp", endpoint=endpoint, methods=["GET", "POST", "DELETE"],
                                      include_in_schema=False))
    app.router.on_startup.append(endpoint.start)
    app.router.on_shutdown.append(endpoint.stop)


if __name__ == "__main__":
    mcp.run("stdio")
