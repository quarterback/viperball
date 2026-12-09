"""Glue between a college season, its book and the lifetime account.

The book lives in the session (so it is saved with the season). Bets live
in the account tables (so they outlive the season). Nothing here touches a
team, a player or the season's money.
"""
from __future__ import annotations

import logging
import zlib
from typing import Dict, List, Optional, Tuple

from engine import dq_account
from engine.dq_book import (Book, LIMITS, MAX_LEGS, PARLAY_LIMIT, PARLAY_MAX_RETURN,
                            find_game, game_key, leg_from, next_games, settle_leg, all_games)

logger = logging.getLogger(__name__)


def get_book(session_id: str, sess: Dict) -> Book:
    book = sess.get("dq_book")
    if not isinstance(book, Book):
        book = Book(seed=zlib.crc32(session_id.encode()))
        sess["dq_book"] = book
    return book


def learn(book: Book, season) -> int:
    """Teach the book every finished game it has not seen, oldest first."""
    done = sorted((g for g in all_games(season) if g.completed and g.home_score is not None),
                  key=lambda g: g.week)
    n = 0
    for g in done:
        if game_key(g) in book.observed:
            continue
        try:
            if book.observe(g):
                n += 1
        except Exception:
            logger.debug("book could not learn from %s", game_key(g), exc_info=True)
            book.observed.add(game_key(g))
    return n


def current_board(session_id: str, sess: Dict, season) -> Tuple[Optional[int], Optional[Dict]]:
    book = get_book(session_id, sess)
    learn(book, season)
    week, games = next_games(season)
    if week is None:
        return None, None
    return week, book.board(season, games, week)


def place(session_id: str, sess: Dict, season, picks: List[Tuple[str, str]], stakes: Dict[str, int],
          parlay_stake: int = 0, user_id: str = "default", ver: str = "") -> List[int]:
    """Book the slip. `picks` is a list of (market id, selection). Singles take
    their own stake from `stakes` (keyed "market|sel"); a parlay stake books
    every pick as one parlay."""
    week, board = current_board(session_id, sess, season)
    if board is None:
        raise ValueError("No games left to bet on this season")
    if ver and ver != board.get("ver"):
        raise ValueError("Prices changed since this slip was made. Check the new prices and place it again.")
    legs = []
    for mid, sel in picks:
        leg = leg_from(board, mid, sel)
        if leg is None:
            raise ValueError("That line is off the board")
        g = find_game(season, leg["game"])
        if g is None or g.completed:
            raise ValueError("That game has been played. Betting closes before kickoff.")
        legs.append(leg)
    if not legs:
        raise ValueError("Add a selection to the slip")
    name = getattr(season, "name", "Season")
    placed = []
    if parlay_stake:
        if len(legs) < 2:
            raise ValueError("A parlay needs two or more legs")
        if len(legs) > MAX_LEGS:
            raise ValueError(f"A parlay takes at most {MAX_LEGS} legs")
        markets = [l["market"] for l in legs]
        if len(set(markets)) != len(markets):
            raise ValueError("A parlay can't take two sides of one market")
        same_game = {}
        for l in legs:
            same_game.setdefault(l["game"], set()).add(l["family"])
        if any(len([x for x in legs if x["game"] == g and x["kind"] in ("moneyline", "spread")]) > 1
               for g in same_game):
            raise ValueError("A moneyline and a spread on the same game can't share a parlay")
        mult = dq_account.status(user_id)["mult"]
        if int(parlay_stake) > PARLAY_LIMIT * mult:
            raise ValueError(f"The most a parlay takes at your status is ₳{int(PARLAY_LIMIT * mult):,}")
        stake = int(parlay_stake)
        odds = 1.0
        for l in legs:
            odds *= l["odds"]
        if stake * odds > PARLAY_MAX_RETURN * mult:
            raise ValueError(f"Parlays return at most ₳{int(PARLAY_MAX_RETURN * mult):,} at your status")
        placed.append(dq_account.place(legs, stake, round(odds, 4), session_id=session_id,
                                       league="college", season=name, week=week, user_id=user_id))
    else:
        mult = dq_account.status(user_id)["mult"]
        for leg in legs:
            stake = int(stakes.get(f"{leg['market']}|{leg['sel']}", 0) or 0)
            if stake <= 0:
                continue
            cap = int(LIMITS[leg["family"]] * mult)
            if stake > cap:
                raise ValueError(f"The most this book takes on {leg['label']} is ₳{cap:,}")
            placed.append(dq_account.place([leg], stake, leg["odds"], session_id=session_id,
                                           league="college", season=name, week=week, user_id=user_id))
        if not placed:
            raise ValueError("Enter a stake")
    return placed


def settle_session(session_id: str, sess: Dict, season=None, user_id: str = "default") -> List[Dict]:
    """Learn from finished games and settle every open bet whose games are
    all final."""
    if sess is None:
        return []
    season = season or sess.get("season")
    if season is None:
        return []
    if sess.get("dq_book") is not None:
        learn(get_book(session_id, sess), season)
    out = []
    before = dq_account.status(user_id)["level"]
    for bet in dq_account.open_bets(session_id, user_id):
        legs = bet["legs"]
        ready = True
        for leg in legs:
            if leg.get("result"):
                continue
            g = find_game(season, leg["game"])
            if g is None:
                leg["result"] = "void"
                continue
            if not g.completed or g.home_score is None:
                ready = False
                continue
            fr = g.full_result or {}
            leg["result"] = settle_leg(leg, fr, float(g.home_score), float(g.away_score))
            leg["final"] = f"{g.away_team} {g.away_score:g}, {g.home_team} {g.home_score:g}"
        if ready:
            res = dq_account.settle(bet["id"], legs, user_id)
            if res:
                out.append(res)
    if out:
        after = dq_account.status(user_id)
        if after["level"] > before:
            sess["dq_tier_up"] = after["tier"]
            dq_account.log("tier_up", session_id, {"tier": after["tier"]}, user_id)
    return out
