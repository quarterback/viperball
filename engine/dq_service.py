"""Glue between a college season, its book and the lifetime account.

The book lives in the session (so it is saved with the season). Bets live
in the account tables (so they outlive the season). Nothing here touches a
team, a player or the season's money.
"""
from __future__ import annotations

import logging
import zlib
from typing import Dict, List, Optional, Tuple

from engine import dq_account, dq_sgp
from engine.dq_book import (Book, BOOST_LIMIT, LIMITS, MAX_LEGS, PARLAY_LIMIT, PARLAY_MAX_RETURN,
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
    legs = legs_for(board, season, picks)
    name = getattr(season, "name", "Season")
    mult = dq_account.status(user_id)["mult"]
    placed = []
    if parlay_stake:
        if any(l.get("boost") for l in legs):
            raise ValueError("A boosted price is a single only. Take it off the parlay.")
        q = quote(board, legs)
        stake = int(parlay_stake)
        if stake > PARLAY_LIMIT * mult:
            raise ValueError(f"The most a parlay takes at your status is ₳{int(PARLAY_LIMIT * mult):,}")
        if stake * q["odds"] > PARLAY_MAX_RETURN * mult:
            raise ValueError(f"Parlays return at most ₳{int(PARLAY_MAX_RETURN * mult):,} at your status")
        placed.append(dq_account.place(q["legs"], stake, q["odds"], session_id=session_id,
                                       league="college", season=name, week=week, user_id=user_id))
    else:
        for leg in legs:
            key = f"BOOST|{leg['boost_id']}" if leg.get("boost") else f"{leg['market']}|{leg['sel']}"
            stake = int(stakes.get(key, 0) or 0)
            if stake <= 0:
                continue
            cap = int((BOOST_LIMIT if leg.get("boost") else LIMITS[leg["family"]]) * mult)
            if stake > cap:
                raise ValueError(f"The most this book takes on {leg['label']} is ₳{cap:,}")
            placed.append(dq_account.place([leg], stake, leg["odds"], session_id=session_id,
                                           league="college", season=name, week=week, user_id=user_id))
        if not placed:
            raise ValueError("Enter a stake")
    return placed


def legs_for(board: Dict, season, picks: List[Tuple[str, str]]) -> List[Dict]:
    legs = []
    for mid, sel in picks:
        if mid == "BOOST":
            leg = boost_leg(board, sel)
        else:
            leg = leg_from(board, mid, sel)
        if leg is None:
            raise ValueError("That line is off the board")
        if season is not None:
            g = find_game(season, leg["game"])
            if g is None or g.completed:
                raise ValueError("That game has been played. Betting closes before kickoff.")
        legs.append(leg)
    if not legs:
        raise ValueError("Add a selection to the slip")
    return legs


def boost_leg(board: Dict, boost_id: str) -> Optional[Dict]:
    for b in board.get("boosts", []):
        if str(b["id"]) == str(boost_id):
            leg = leg_from(board, b["market"], b["sel"])
            if leg is None:
                return None
            leg.update(odds=b["odds"], boost=True, boost_id=b["id"], was=b["was"],
                       label=f"Boost: {leg['label']}")
            return leg
    return None


def quote(board: Dict, legs: List[Dict]) -> Dict:
    """The combined price of a parlay. Legs from one game are priced together
    (a same game parlay); groups from different games multiply."""
    if len(legs) < 2:
        raise ValueError("A parlay needs two or more legs")
    if len(legs) > MAX_LEGS:
        raise ValueError(f"A parlay takes at most {MAX_LEGS} legs")
    markets = [l["market"] for l in legs]
    if len(set(markets)) != len(markets):
        raise ValueError("A parlay can't take two sides of one market")
    groups: Dict[str, List[Dict]] = {}
    for l in legs:
        groups.setdefault(l["game"], []).append(l)
    models = {g["key"]: g.get("model") for g in board["games"]}
    odds = 1.0
    out_legs = []
    sgps = []
    for key, gl in groups.items():
        if len(gl) == 1:
            odds *= gl[0]["odds"]
            out_legs.append(dict(gl[0]))
            continue
        model = models.get(key)
        if not model:
            raise ValueError("This game can't be combined in a same game parlay")
        sp = dq_sgp.price(model, [dict(l) for l in gl])
        if sp is None:
            raise ValueError(f"These {gl[0]['matchup']} picks can't all land together, so the book won't price them")
        odds *= sp["odds"]
        sgps.append({"game": key, "matchup": gl[0]["matchup"], "legs": len(gl), **sp})
        for l in gl:
            out_legs.append(dict(l, sgp=key, sgp_ratio=sp["ratio"], sgp_p=sp["p"]))
    return {"odds": round(odds, 4), "legs": out_legs, "sgp": sgps}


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


#: The book's cut when it buys a bet back early.
CASHOUT_MARGIN = 0.06


def cash_out_value(bet: Dict, season) -> Optional[int]:
    """What the book pays now to close an open bet: its return times the
    book's chance it still wins, less the cash out cut. None when a leg has
    already lost or nothing is left to play."""
    if bet["status"] != "open":
        return None
    chance = 1.0
    groups: Dict[str, float] = {}
    open_left = False
    for leg in bet["legs"]:
        g = find_game(season, leg["game"]) if season is not None else None
        if g is not None and g.completed and g.home_score is not None:
            res = settle_leg(leg, g.full_result or {}, float(g.home_score), float(g.away_score))
            if res == "lost":
                return None
            continue
        open_left = True
        if leg.get("sgp"):
            groups[leg["sgp"]] = float(leg.get("sgp_p") or 0.5)
        else:
            chance *= float(leg.get("book_p") or 1 / float(leg["odds"]))
    if not open_left:
        return None
    for p in groups.values():
        chance *= p
    return max(1, int(bet["stake"] + bet["to_win"]) * chance * (1 - CASHOUT_MARGIN)).__int__()


def cash_out(session_id: str, sess: Dict, season, bet_id: int, user_id: str = "default") -> Dict:
    bet = next((b for b in dq_account.open_bets(session_id, user_id) if b["id"] == int(bet_id)), None)
    if bet is None:
        raise ValueError("That bet is already settled")
    value = cash_out_value(bet, season)
    if value is None:
        raise ValueError("This bet can't be cashed out now")
    res = dq_account.cash_out(bet["id"], value, user_id)
    dq_account.log("cash_out", session_id, {"bet": bet["id"], "stake": bet["stake"], "value": value})
    return res
