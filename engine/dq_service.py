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
          parlay_stake: int = 0, user_id: str = "default", ver: str = "", bonus: bool = False) -> List[int]:
    """Book the slip. `picks` is a list of (market id, selection). Singles take
    their own stake from `stakes` (keyed "market|sel"); a parlay stake books
    every pick as one parlay."""
    week, board = current_board(session_id, sess, season)
    if board is None:
        raise ValueError("No games are left to bet on this season. Markets and your account stay open.")
    if ver and ver != board.get("ver"):
        raise ValueError("Prices changed after you built this slip. Check the new prices and place it again.")
    legs = legs_for(board, season, picks)
    name = getattr(season, "name", "Season")
    mult = dq_account.status(user_id)["mult"]
    placed = []
    if parlay_stake:
        if any(l.get("boost") for l in legs):
            raise ValueError("You can bet a boosted price only as a single. Remove it from the parlay, or place the slip as singles.")
        q = quote(board, legs)
        stake = int(parlay_stake)
        if stake > PARLAY_LIMIT * mult:
            raise ValueError(f"The most you can stake on a parlay at your status is {dq_account.bucks(PARLAY_LIMIT * mult)}. Lower the stake.")
        if stake * q["odds"] > PARLAY_MAX_RETURN * mult:
            raise ValueError(f"This parlay would return more than {dq_account.bucks(PARLAY_MAX_RETURN * mult)}, the most at your status. Lower the stake or remove a leg.")
        placed.append(dq_account.place(q["legs"], stake, q["odds"], session_id=session_id,
                                       league="college", season=name, week=week, user_id=user_id, bonus=bonus))
    else:
        for leg in legs:
            key = f"BOOST|{leg['boost_id']}" if leg.get("boost") else f"{leg['market']}|{leg['sel']}"
            stake = int(stakes.get(key, 0) or 0)
            if stake <= 0:
                continue
            cap = int((BOOST_LIMIT if leg.get("boost") else LIMITS[leg["family"]]) * mult)
            if stake > cap:
                raise ValueError(f"The most you can stake on {leg['label']} is {dq_account.bucks(cap)}. Lower the stake.")
            placed.append(dq_account.place([leg], stake, leg["odds"], session_id=session_id,
                                           league="college", season=name, week=week, user_id=user_id, bonus=bonus))
        if not placed:
            raise ValueError("Enter a stake of ₳1 or more.")
    return placed


def legs_for(board: Dict, season, picks: List[Tuple[str, str]]) -> List[Dict]:
    legs = []
    for mid, sel in picks:
        if mid == "BOOST":
            leg = boost_leg(board, sel)
        else:
            leg = leg_from(board, mid, sel)
        if leg is None:
            raise ValueError("That price is no longer on the board. Choose again from the current prices.")
        if season is not None:
            g = find_game(season, leg["game"])
            if g is None or g.completed:
                raise ValueError("That game is over. Betting closes at kickoff.")
        legs.append(leg)
    if not legs:
        raise ValueError("Your slip is empty. Select a price to add it.")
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
        raise ValueError("A parlay needs at least two legs. Add another price, or place it as a single.")
    if len(legs) > MAX_LEGS:
        raise ValueError(f"A parlay can have at most {MAX_LEGS} legs. Remove some, or place them as singles.")
    markets = [l["market"] for l in legs]
    if len(set(markets)) != len(markets):
        raise ValueError("This parlay has both sides of one market. Remove one of them.")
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
            raise ValueError("The book can't combine prices from this game yet. Place them as singles.")
        sp = dq_sgp.price(model, [dict(l) for l in gl])
        if sp is None:
            raise ValueError(f"These {gl[0]['matchup']} picks can't all win together, so the book won't price them. Remove one of them.")
        odds *= sp["odds"]
        sgps.append({"game": key, "matchup": gl[0]["matchup"], "legs": len(gl), **sp})
        for l in gl:
            out_legs.append(dict(l, sgp=key, sgp_ratio=sp["ratio"], sgp_p=sp["p"]))
    return {"odds": round(odds, 4), "legs": out_legs, "sgp": sgps}


def season_key(session_id: str, season) -> str:
    """A dynasty keeps one save id across seasons, so weekly records (rate
    steps, billing cycles) are kept per save and season."""
    name = getattr(season, "name", "") or ""
    return f"{session_id}|{name}" if name else session_id


def settle_session(session_id: str, sess: Dict, season=None, user_id: str = "default") -> List[Dict]:
    """Learn from finished games and settle every open bet whose games are
    all final, for you and every persona. Then the credit side: payouts go to
    what each account owes, each finished sim week closes a billing cycle,
    margin calls are made, and personas on autopilot play the next board."""
    if user_id != "default":
        return _settle_session(session_id, sess, season, user_id)
    season = season or (sess or {}).get("season")
    out = []
    for uid in dq_account.everyone():
        res = _settle_session(session_id, sess, season, uid)
        if uid == dq_account.active():
            out = res
    if sess is None or season is None:
        return out
    try:
        from engine import dq_credit, dq_personas
        weeks = sorted({g.week for g in all_games(season) if g.completed})
        for uid in dq_account.everyone():
            dq_personas.margin_calls(session_id, sess, season, uid)
            dq_credit.sweep(uid)
            dq_credit.cycles(season_key(session_id, season), weeks, uid)
        dq_personas.act(session_id, sess, season)
    except Exception:
        logger.debug("credit cycle or autopilot skipped", exc_info=True)
    return out


def _settle_session(session_id: str, sess: Dict, season=None, user_id: str = "default") -> List[Dict]:
    if sess is None:
        return []
    season = season or sess.get("season")
    if season is None:
        return []
    if sess.get("dq_book") is not None:
        learn(get_book(session_id, sess), season)
        try:
            from engine import dq_lines
            dq_lines.record(session_id, season, get_book(session_id, sess))
        except Exception:
            logger.debug("closing lines skipped", exc_info=True)
    if sess.get("dq_fantasy") is not None:
        from engine import dq_fantasy
        dq_fantasy.learn(dq_fantasy.state(sess), [g for g in all_games(season) if g.completed])
    try:
        from engine import toast
        toast.tick(season_key(session_id, season), [g.week for g in all_games(season) if g.completed])
    except Exception:
        logger.debug("toast rate step skipped", exc_info=True)
    out = []
    before = dq_account.status(user_id)["level"]
    from engine import dq_market
    if sess.get("dq_market") is not None:
        try:
            markets(session_id, sess, season)      # resolve contracts before combos read them
        except Exception:
            logger.debug("market refresh skipped", exc_info=True)
    for bet in dq_account.open_bets(session_id, user_id):
        legs = bet["legs"]
        ready = True
        for leg in legs:
            if leg.get("result"):
                continue
            if leg.get("kind") == "future":
                res = dq_market.combo_leg_result(sess, leg)
                if res is None:
                    ready = False
                else:
                    leg["result"] = res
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
    try:
        if sess.get("dq_market") is not None:
            markets(session_id, sess, season)
        out += [dict(r, status="fantasy") for r in fantasy_settle(session_id, sess, season, user_id)]
    except Exception:
        logger.debug("market or fantasy settlement skipped", exc_info=True)
    try:
        from engine import dq_games
        out += [dict(r, status="game") for r in dq_games.settle(session_id, sess, season, user_id)]
    except Exception:
        logger.debug("pick 'em and pool settlement skipped", exc_info=True)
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
    if any(leg.get("kind") == "future" for leg in bet["legs"]):
        return None          # combos ride to settlement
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
        raise ValueError("This bet is already settled.")
    value = cash_out_value(bet, season)
    if value is None:
        raise ValueError("You can't cash out this bet. A leg has already lost, or every game is over.")
    res = dq_account.cash_out(bet["id"], value, user_id)
    dq_account.log("cash_out", session_id, {"bet": bet["id"], "stake": bet["stake"], "value": value})
    return res


# ── markets and fantasy ──────────────────────────────────────────────────────

def playoff_size(sess: Dict, season) -> int:
    return min(int((sess.get("config") or {}).get("playoff_size", 8) or 8),
               len(getattr(season, "teams", {}) or {}))


def markets(session_id: str, sess: Dict, season) -> Dict:
    from engine import dq_market
    book = get_book(session_id, sess)
    learn(book, season)
    return dq_market.refresh(session_id, sess, season, book, playoff_size(sess, season))


def fantasy_week(sess: Dict, season):
    """The week the next contest runs on, and its games."""
    week, games = next_games(season)
    return week, games


def fantasy_settle(session_id: str, sess: Dict, season, user_id: str = "default") -> List[Dict]:
    from engine import dq_fantasy
    out = []
    weeks = sorted({e["week"] for e in dq_account.entries(session_id, user_id, status="open")})
    for w in weeks:
        games = [g for g in all_games(season) if g.week == w and g.home_team and g.away_team]
        out += dq_fantasy.settle_week(session_id, sess, season, w, games, user_id)
    return out
