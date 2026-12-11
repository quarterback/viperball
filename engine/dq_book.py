"""The DraftyQueenz book: lines, props and settlement for college games.

The book does not see the engine. Like a real book it starts from what it
can see before a ball is kicked (each roster's quality) and learns from
every finished game: team strength, how many points teams score and
allow, how often a game has a pindown or a bell, how many flags crews
throw. So its lines follow the sport as it changes, and early in a season,
or after a rules change, it knows less.

Every market belongs to a family: sides, totals, scoring props and
officiating props. Each family has a hidden sharpness that drifts from one
three week stretch to the next. In a soft stretch the book's numbers carry
more error and a bettor who reads the sport well can beat it; in a sharp
stretch the error is small and the book's margin wins. The book report
reveals each stretch's sharpness once the stretch is over.

Prices carry the book's margin (the hold): about 4.5 percent on sides and
totals, more on props, most on the first score market, as real books do.
A parlay multiplies its legs' prices, so its margin compounds.

Scores move in half points (a bell is worth half a point), so a half point
line could land exactly. Spreads and totals use quarter point lines
(4.25, 61.75) instead: every bet on them wins or loses.
"""
from __future__ import annotations

import math
import random
import zlib
from typing import Dict, List, Optional, Tuple

VERSION = 1
SEGMENT_WEEKS = 3

FAMILY_LABEL = {"sides": "Moneyline and Spread", "totals": "Totals", "scoring": "Scoring Props",
                "players": "Player Props", "officiating": "Officiating Props"}
#: The book's margin: the share by which a market's prices add up past 100
#: percent.
MARGIN = {"player_yards": 0.08, "player_td": 0.10, "player_kp": 0.08, "player_tackles": 0.08,
          "moneyline": 0.045, "spread": 0.045, "total": 0.045, "team_total": 0.06,
          "first_score": 0.15, "pindown": 0.08, "discount": 0.08, "bells": 0.07,
          "half_point": 0.06, "touchdowns": 0.07, "snap_kicks": 0.07,
          "flags": 0.09, "overturn": 0.10, "challenge": 0.10,
          "alt_spread": 0.06, "alt_total": 0.06, "player_td2": 0.14, "player_ms": 0.12}
FAMILY_OF = {"player_yards": "players", "player_td": "players", "player_kp": "players",
             "player_tackles": "players", "moneyline": "sides", "spread": "sides", "total": "totals", "team_total": "totals",
             "first_score": "scoring", "pindown": "scoring", "discount": "scoring",
             "bells": "scoring", "half_point": "scoring", "touchdowns": "scoring",
             "snap_kicks": "scoring", "flags": "officiating", "overturn": "officiating",
             "challenge": "officiating", "alt_spread": "sides", "alt_total": "totals",
             "player_td2": "players", "player_ms": "players"}
#: Alternate lines: points added to the posted line, each side of it.
ALT_STEPS = (-12, -6, 6, 12)
#: Player milestones: the stat, the threshold and how it reads.
MILESTONES = (("apy", 150, "150+ all purpose yards"),)
#: The book's own error at normal sharpness: points on lines, log odds on
#: probabilities, log scale on counts. Props are softer than sides.
LINE_ERROR = {"spread": 1.6, "total": 2.4, "team_total": 1.8, "flags": 0.8,
              "player_yards": 6.0, "player_kp": 8.0, "player_tackles": 0.6}
PROB_ERROR = {"player_td": 0.20, "pindown": 0.20, "discount": 0.20, "overturn": 0.22, "challenge": 0.22,
              "first_score": 0.18}
COUNT_ERROR = {"bells": 0.15, "touchdowns": 0.10, "snap_kicks": 0.15}

#: Most a single bet may stake, by family.
LIMITS = {"sides": 1_000_000, "totals": 750_000, "scoring": 250_000, "players": 100_000,
          "officiating": 150_000}
#: Most a boosted price may stake, and how much a boost lengthens a price's
#: winnings (a +150 boosted by 30 percent is +195).
BOOST_LIMIT = 25_000
BOOST = 0.30
BOOSTS_PER_WEEK = 3
#: Most a parlay may stake, and most it may return.
PARLAY_LIMIT = 250_000
PARLAY_MAX_RETURN = 25_000_000
MAX_LEGS = 12

FIRST_SCORE = (("touchdown", "Touchdown (9)", 9.0), ("discount", "Discount (6)", 6.0),
               ("snap_kick", "Snap kick or free kick (5)", 5.0),
               ("field_goal", "Field goal (3)", 3.0), ("safety", "Safety (2)", 2.0),
               ("pindown", "Pindown (1)", 1.0), ("bell", "Bell (½)", 0.5))
FIRST_SCORE_PRIOR = {"touchdown": 0.50, "discount": 0.03, "snap_kick": 0.20,
                     "field_goal": 0.08, "safety": 0.02, "pindown": 0.04, "bell": 0.13}
#: League per game priors before any game has been played, and how many
#: games of weight each carries.
PRIORS = {"total": (58.0, 30), "total_var": (15.0 ** 2, 30), "margin_var": (20.0 ** 2, 30),
          "team_var": (11.0 ** 2, 30), "home_edge": (1.4, 40),
          "bells": (1.6, 20), "pindowns": (0.2, 20), "discounts": (0.18, 20),
          "touchdowns": (4.6, 20), "snap_kicks": (1.6, 20), "flags": (14.0, 20),
          "flags_var": (16.0, 20), "overturn": (0.30, 20), "challenge": (0.32, 20)}
TEAM_PRIOR_GAMES = 6
#: Points of margin per point of roster quality (top 22 overall average),
#: from the coaches' pregame model (12 quality points per unit of log odds).
QUALITY_TO_POINTS = 0.98
#: Player stats the book follows, and how many games of the position's
#: average it blends into a player's own record.
PLAYER_STATS = ("apy", "tds", "kpy", "tackles")
PLAYER_PRIOR_GAMES = 3
#: A player gets a kick pass yards line only once she has shown she throws:
#: at least two games on record and this many kick pass yards a game of her
#: own. Without it, the position average (set by starting passers) would give
#: a backup or a kicker who has never thrown a starter's line.
PASSER_MIN_GAMES = 2
PASSER_MIN_KPY = 25.0
#: A regular in a stat: at least PASSER_MIN_GAMES games and this much of it a
#: game of her own. Only regulars get a line in that stat.
REGULAR_MIN = {"apy": 20.0, "kpy": PASSER_MIN_KPY, "tackles": 2.0, "tds": 0.0}
OFFENSE = ("Zeroback", "Viper", "Halfback", "Wingback", "Slotback", "Upback", "Split End")
DEFENSE = ("Wide Monitor", "Rover", "Keeper", "Defensive Line")
COUNT_STATS = ("bells", "pindowns", "discounts", "touchdowns", "snap_kicks", "flags")


# ── small maths ──────────────────────────────────────────────────────────────

def _phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _logit(p: float) -> float:
    p = min(0.995, max(0.005, p))
    return math.log(p / (1 - p))


def _expit(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _poisson_over(lam: float, line: float) -> float:
    """P(X > line) for a Poisson count and a half point line."""
    k = int(math.floor(line))
    term = math.exp(-lam)
    cdf = term
    for i in range(1, k + 1):
        term *= lam / i
        cdf += term
    return max(0.0, 1.0 - cdf)


def quarter_line(x: float) -> float:
    """The nearest line ending in .25 or .75."""
    return math.floor(x * 2) / 2 + 0.25


def american(decimal: float) -> str:
    if decimal >= 2.0:
        return "+%d" % round((decimal - 1) * 100)
    return "%d" % round(-100 / (decimal - 1))


def _price(probs: List[float], margin: float) -> List[float]:
    """Decimal prices for outcomes with these book probabilities.

    The margin is spread by the power method: each implied chance is the
    book chance raised to a power just under 1, so long shots carry more of
    the margin than favourites, as at a real book."""
    ps = [min(0.97, max(0.004, p)) for p in probs]
    lo, hi = 0.5, 1.0
    for _ in range(40):
        k = (lo + hi) / 2
        if sum(p ** k for p in ps) > 1 + margin:
            lo = k
        else:
            hi = k
    return [round(1.0 / min(0.985, p ** hi), 3) for p in ps]


def _stable_rng(*parts) -> random.Random:
    return random.Random(zlib.crc32("|".join(str(p) for p in parts).encode()))


def game_key(game) -> str:
    return f"{game.week}|{game.home_team}|{game.away_team}"


# ── the book ─────────────────────────────────────────────────────────────────

class Book:
    """The book's memory for one season. Kept in the session, so it is saved
    with it."""

    def __init__(self, seed: int):
        self.version = VERSION
        self.seed = int(seed)
        self.teams: Dict[str, Dict] = {}
        self.league = {k: v[0] for k, v in PRIORS.items()}
        self.league_n = 0
        self.first_score = dict(FIRST_SCORE_PRIOR)
        self.first_score_n = 0
        self.observed: set = set()
        self.boards: Dict[int, Dict] = {}
        self.players: Dict[str, Dict] = {}
        self.positions: Dict[str, Dict] = {}

    # ── what the book knows ──
    def _team(self, name: str, season=None) -> Dict:
        t = self.teams.get(name)
        if t is None:
            q = None
            if season is not None:
                team = (getattr(season, "teams", {}) or {}).get(name)
                if team is not None and getattr(team, "players", None):
                    vals = sorted((float(p.overall) for p in team.players), reverse=True)[:22]
                    q = sum(vals) / max(1, len(vals))
            t = {"q": q, "r": 0.0, "o": 0.0, "d": 0.0, "n": 0,
                 "counts": {k: 0.0 for k in COUNT_STATS}}
            self.teams[name] = t
        return t

    def _set_priors(self, season) -> None:
        names = list((getattr(season, "teams", {}) or {}).keys())
        for n in names:
            self._team(n, season)
        qs = [t["q"] for t in self.teams.values() if t["q"] is not None]
        if not qs:
            return
        mean_q = sum(qs) / len(qs)
        for t in self.teams.values():
            if t["n"] == 0 and t["q"] is not None and not t.get("primed"):
                t["r"] = (t["q"] - mean_q) * QUALITY_TO_POINTS
                # Offense and defense strength: a strong team scores more
                # and allows less.
                t["o"] = t["r"] / 2
                t["d"] = t["r"] / 2
                t["primed"] = True

    def expected(self, home: str, away: str, neutral: bool) -> Dict:
        th, ta = self.teams[home], self.teams[away]
        edge = 0.0 if neutral else self.league["home_edge"]
        half = self.league["total"] / 2
        pts_h = half + th["o"] - ta["d"] + edge / 2
        pts_a = half + ta["o"] - th["d"] - edge / 2
        margin = (th["r"] - ta["r"] + edge) * 0.5 + (pts_h - pts_a) * 0.5
        return {"margin": margin, "total": pts_h + pts_a, "home": pts_h, "away": pts_a,
                "margin_sd": math.sqrt(self.league["margin_var"]),
                "total_sd": math.sqrt(self.league["total_var"]),
                "team_sd": math.sqrt(self.league["team_var"])}

    def count_mean(self, stat: str, home: str, away: str) -> float:
        lm = max(0.01, self.league[stat])
        f = 1.0
        for name in (home, away):
            t = self.teams[name]
            rate = (t["counts"][stat] + TEAM_PRIOR_GAMES * lm) / (t["n"] + TEAM_PRIOR_GAMES)
            f *= rate / lm
        return lm * f

    # ── learning ──
    def observe(self, game, result: Optional[Dict] = None) -> bool:
        """Learn from a finished game. Each game is learned once."""
        key = game_key(game)
        if key in self.observed or game.home_score is None or game.away_score is None:
            return False
        fr = result if result is not None else (game.full_result or {})
        stats = fr.get("stats") or {}
        th = self._team(game.home_team)
        ta = self._team(game.away_team)
        neutral = bool(getattr(game, "neutral_site_location", None))
        exp = self.expected(game.home_team, game.away_team, neutral)
        hs, as_ = float(game.home_score), float(game.away_score)
        margin, total = hs - as_, hs + as_
        k = max(0.06, 0.32 / (1 + 0.12 * min(th["n"], ta["n"])))
        res_m = margin - exp["margin"]
        th["r"] += k * res_m / 2
        ta["r"] -= k * res_m / 2
        res_h = hs - exp["home"]
        res_a = as_ - exp["away"]
        th["o"] += k * res_h / 2
        ta["d"] -= k * res_h / 2
        ta["o"] += k * res_a / 2
        th["d"] -= k * res_a / 2
        if not neutral:
            self._mean("home_edge", margin - (exp["margin"] - self.league["home_edge"]))
        self._mean("total", total)
        self._mean("total_var", (total - exp["total"]) ** 2)
        self._mean("margin_var", res_m ** 2)
        self._mean("team_var", (res_h ** 2 + res_a ** 2) / 2)
        counts = game_counts(fr)
        for stat in COUNT_STATS:
            if counts.get(stat) is None:
                continue
            self._mean(stat, counts[stat])
            th["counts"][stat] += counts[stat]
            ta["counts"][stat] += counts[stat]
        if counts.get("flags") is not None:
            self._mean("flags_var", (counts["flags"] - self.league["flags"]) ** 2)
        ref = fr.get("referee") or {}
        if ref.get("replay_review"):
            self._mean("overturn", 1.0 if ref.get("overturned_calls") else 0.0)
            self._mean("challenge", 1.0 if ref.get("challenged_calls") else 0.0)
        first = first_score_kind(fr)
        if first:
            w = 1.0 / (self.first_score_n + 30)
            for kind in self.first_score:
                self.first_score[kind] += w * ((1.0 if kind == first else 0.0) - self.first_score[kind])
            self.first_score_n += 1
        self._observe_players(fr, game.home_team, game.away_team)
        th["n"] += 1
        ta["n"] += 1
        self.league_n += 1
        self.observed.add(key)
        return True

    # ── players ──
    def _observe_players(self, fr: Dict, home: str, away: str) -> None:
        if not hasattr(self, "players"):
            self.players, self.positions = {}, {}
        ps = fr.get("player_stats") or {}
        for side, team in (("home", home), ("away", away)):
            for row in ps.get(side) or []:
                pid = row.get("player_id")
                pos = row.get("position") or ""
                if not pid or not (row.get("offensive_snaps") or row.get("defensive_snaps")):
                    continue
                vals = player_line(row)
                pl = self.players.setdefault(pid, {"name": row.get("name", ""), "team": team, "pos": pos,
                                                   "n": 0, "sum": {k: 0.0 for k in PLAYER_STATS},
                                                   "sq": {k: 0.0 for k in PLAYER_STATS}})
                pl.update(team=team, pos=pos, name=row.get("name", pl["name"]))
                pl["n"] += 1
                pp = self.positions.setdefault(pos, {"n": 0, "sum": {k: 0.0 for k in PLAYER_STATS},
                                                     "sq": {k: 0.0 for k in PLAYER_STATS}})
                pp["n"] += 1
                for k in PLAYER_STATS:
                    pl["sum"][k] += vals[k]
                    pl["sq"][k] += vals[k] ** 2
                    pp["sum"][k] += vals[k]
                    pp["sq"][k] += vals[k] ** 2

    def regular(self, pid: str, stat: str) -> bool:
        """Whether a player has enough of a stat of her own to be priced in it."""
        pl = getattr(self, "players", {}).get(pid)
        return (bool(pl) and pl["n"] >= PASSER_MIN_GAMES
                and pl["sum"][stat] / pl["n"] >= REGULAR_MIN.get(stat, 0.0))

    def player_mean(self, pid: str, stat: str) -> Tuple[float, float]:
        """A player's expected stat and its spread, blended with her position."""
        pl = self.players[pid]
        pp = self.positions.get(pl["pos"]) or {"n": 0, "sum": {}, "sq": {}}
        pn = max(1, pp["n"])
        pm = pp["sum"].get(stat, 0.0) / pn
        pvar = max(1.0, pp["sq"].get(stat, 0.0) / pn - pm ** 2)
        k = PLAYER_PRIOR_GAMES
        mean = (pl["sum"][stat] + k * pm) / (pl["n"] + k)
        if pl["n"] >= 4:
            own = pl["sq"][stat] / pl["n"] - (pl["sum"][stat] / pl["n"]) ** 2
            var = (own * pl["n"] + pvar * k) / (pl["n"] + k)
        else:
            var = pvar
        # Spread grows with the mean: a star's yards swing more than a backup's.
        cv_sd = math.sqrt(max(1.0, var))
        return mean, cv_sd

    def throws(self, pid: str) -> bool:
        """Whether a player has thrown enough kick passes of her own to price."""
        return self.regular(pid, "kpy")

    def team_players(self, team: str) -> List[str]:
        return [pid for pid, pl in getattr(self, "players", {}).items() if pl["team"] == team and pl["n"] >= 1]

    def _mean(self, key: str, value: float) -> None:
        weight = PRIORS[key][1]
        self.league[key] += (value - self.league[key]) / (self.league_n + weight)

    # ── sharpness ──
    def sharpness(self, family: str, segment: int) -> float:
        """The hidden error multiplier for a family in a three week stretch:
        a drifting walk around 1, from about 0.45 (sharp) to 2.2 (soft)."""
        rng = _stable_rng(self.seed, "sharp", family)
        x = rng.gauss(0, 0.35)
        for _ in range(max(0, segment)):
            x = 0.55 * x + rng.gauss(0, 0.42)
        return round(math.exp(max(-0.8, min(0.8, x))), 2)

    @staticmethod
    def segment(week: int) -> int:
        if week >= 900:
            return 99
        return max(0, (int(week) - 1) // SEGMENT_WEEKS)

    @staticmethod
    def sharpness_label(s: float) -> str:
        return "soft" if s >= 1.35 else "sharp" if s <= 0.75 else "normal"

    # ── the board ──
    def board(self, season, games: List, week: int) -> Dict:
        """This week's markets, made once and kept until the games are played."""
        b = self.boards.get(week)
        keys = [game_key(g) for g in games]
        if b is not None and [g["key"] for g in b["games"]] == keys:
            return b
        self._set_priors(season)
        for g in games:
            self._team(g.home_team, season)
            self._team(g.away_team, season)
        seg = self.segment(week)
        sharp = {f: self.sharpness(f, seg) for f in FAMILY_LABEL}
        out = []
        for g in games:
            out.append(self._game_markets(g, week, sharp, season))
        b = {"week": week, "segment": seg, "games": out, "boosts": self._boosts(out, week)}
        # The quote version: changes whenever any price on the board changes,
        # so a slip made from an older board is refused, not filled at new prices.
        b["ver"] = "%08x" % zlib.crc32(repr([(m["id"], [o["odds"] for o in m["options"]])
                                              for g in out for m in g["markets"]]).encode())
        self.boards[week] = b
        return b

    def _game_markets(self, g, week: int, sharp: Dict[str, float], season) -> Dict:
        key = game_key(g)
        neutral = bool(getattr(g, "neutral_site_location", None))
        e = self.expected(g.home_team, g.away_team, neutral)
        rng = _stable_rng(self.seed, "board", key)
        H, A = g.home_team, g.away_team
        markets = []

        def err(kind, scale_table):
            fam = FAMILY_OF[kind]
            return rng.gauss(0, scale_table[kind] * sharp[fam])

        # Sides: one jittered margin drives the spread and the moneyline.
        mu = e["margin"] + err("spread", LINE_ERROR)
        sd = e["margin_sd"]
        p_home = 1 - _phi((0.25 - mu) / sd)
        p_away = _phi((-0.25 - mu) / sd)
        z = p_home + p_away
        fair_mu, fair_home = e["margin"], 1 - _phi((0.25 - e["margin"]) / sd)
        markets.append(_market(key, "moneyline", "Moneyline", [
            (H, H, None, p_home / z), (A, A, None, p_away / z)],
            fair=[fair_home, 1 - fair_home]))
        line = quarter_line(mu)      # home margin line
        p_cover = 1 - _phi((line - mu) / sd)
        fair_cover = 1 - _phi((line - fair_mu) / sd)
        markets.append(_market(key, "spread", "Spread", [
            ("home", f"{H} {_signed(-line)}", -line, p_cover),
            ("away", f"{A} {_signed(line)}", line, 1 - p_cover)],
            fair=[fair_cover, 1 - fair_cover]))
        for step in ALT_STEPS:
            alt = line + step
            pc = 1 - _phi((alt - mu) / sd)
            fc = 1 - _phi((alt - fair_mu) / sd)
            markets.append(_market(key, "alt_spread", f"Alt spread • {H} {_signed(-alt)}", [
                ("home", f"{H} {_signed(-alt)}", -alt, pc),
                ("away", f"{A} {_signed(alt)}", alt, 1 - pc)],
                fair=[fc, 1 - fc], side="%+d" % step, extra={"phrase": "alt spread"}))
        # Totals.
        mu_t = e["total"] + err("total", LINE_ERROR)
        t_line = quarter_line(mu_t)
        p_over = 1 - _phi((t_line - mu_t) / e["total_sd"])
        fair_over = 1 - _phi((t_line - e["total"]) / e["total_sd"])
        markets.append(_market(key, "total", "Total points", [
            ("over", f"Over {t_line:g}", t_line, p_over),
            ("under", f"Under {t_line:g}", t_line, 1 - p_over)], fair=[fair_over, 1 - fair_over]))
        for step in ALT_STEPS:
            alt = t_line + step * 1.5
            po = 1 - _phi((alt - mu_t) / e["total_sd"])
            fo = 1 - _phi((alt - e["total"]) / e["total_sd"])
            markets.append(_market(key, "alt_total", f"Alt total {alt:g}", [
                ("over", f"Over {alt:g}", alt, po),
                ("under", f"Under {alt:g}", alt, 1 - po)], fair=[fo, 1 - fo], side="%+d" % step,
                extra={"phrase": "alt total"}))
        for side, name, pts in (("home", H, e["home"]), ("away", A, e["away"])):
            mu_s = pts + err("team_total", LINE_ERROR)
            s_line = quarter_line(mu_s)
            p = 1 - _phi((s_line - mu_s) / e["team_sd"])
            fp = 1 - _phi((s_line - pts) / e["team_sd"])
            markets.append(_market(key, "team_total", f"{name} points", [
                ("over", f"Over {s_line:g}", s_line, p),
                ("under", f"Under {s_line:g}", s_line, 1 - p)], fair=[fp, 1 - fp], side=side))
        # Scoring props.
        fs = dict(self.first_score)
        jit = {k: v * math.exp(err("first_score", PROB_ERROR)) for k, v in fs.items()}
        zj, zf = sum(jit.values()), sum(fs.values())
        markets.append(_market(key, "first_score", "First score of the game",
                               [(k, lab, None, jit[k] / zj) for k, lab, _ in FIRST_SCORE],
                               fair=[fs[k] / zf for k, _, _ in FIRST_SCORE]))
        for kind, stat, label in (("pindown", "pindowns", "Any pindown"),
                                  ("discount", "discounts", "Any discount")):
            lam = self.count_mean(stat, H, A)
            fp = 1 - math.exp(-lam)
            p = _expit(_logit(fp) + err(kind, PROB_ERROR))
            markets.append(_market(key, kind, label, [("yes", "Yes", None, p), ("no", "No", None, 1 - p)],
                                   fair=[fp, 1 - fp]))
        lam_b = self.count_mean("bells", H, A)
        lam_bj = lam_b * math.exp(err("bells", COUNT_ERROR))
        fp_half = (1 - math.exp(-2 * lam_b)) / 2
        p_half = (1 - math.exp(-2 * lam_bj)) / 2
        markets.append(_market(key, "half_point", "Final total ends in a half point", [
            ("yes", "Yes, a half point", None, p_half), ("no", "No, a whole number", None, 1 - p_half)],
            fair=[fp_half, 1 - fp_half]))
        for kind, stat, label in (("bells", "bells", "Bells"), ("touchdowns", "touchdowns", "Touchdowns"),
                                  ("snap_kicks", "snap_kicks", "Snap kicks and free kicks made")):
            lam = self.count_mean(stat, H, A)
            lam_j = lam * math.exp(err(kind, COUNT_ERROR))
            c_line = _count_line(lam_j)
            p = _poisson_over(lam_j, c_line)
            fp = _poisson_over(lam, c_line)
            markets.append(_market(key, kind, label, [
                ("over", f"Over {c_line:g}", c_line, p), ("under", f"Under {c_line:g}", c_line, 1 - p)],
                fair=[fp, 1 - fp]))
        # Officiating props.
        f_mu = self.count_mean("flags", H, A)
        f_sd = math.sqrt(max(4.0, self.league["flags_var"]))
        f_line = math.floor(f_mu + err("flags", LINE_ERROR)) + 0.5
        p = 1 - _phi((f_line - (f_mu + err("flags", LINE_ERROR) * 0.5)) / f_sd)
        fp = 1 - _phi((f_line - f_mu) / f_sd)
        markets.append(_market(key, "flags", "Flags thrown", [
            ("over", f"Over {f_line:g}", f_line, p), ("under", f"Under {f_line:g}", f_line, 1 - p)],
            fair=[fp, 1 - fp]))
        model = {"mu": mu, "sd": sd, "mu_t": mu_t, "sd_t": e["total_sd"],
                 "first": {k: jit[k] / zj for k in jit}, "flags": [f_mu, f_sd], "lam": {}, "p": {},
                 "players": {}}
        for kind, label in (("overturn", "A call is overturned on review"),
                            ("challenge", "A coach throws a challenge")):
            fp = self.league[kind]
            p = _expit(_logit(fp) + err(kind, PROB_ERROR))
            model["p"][kind] = p
            markets.append(_market(key, kind, label, [("yes", "Yes", None, p), ("no", "No", None, 1 - p)],
                                   fair=[fp, 1 - fp]))
        for m in markets:
            if m["kind"] in ("bells", "touchdowns", "snap_kicks"):
                line = m["options"][0]["line"]
                model["lam"][m["kind"]] = _lam_for(m["options"][0]["book_p"], line)
            elif m["kind"] in ("pindown", "discount"):
                model["lam"][m["kind"]] = -math.log(max(1e-6, 1 - m["options"][0]["book_p"]))
            elif m["kind"] == "half_point":
                model["lam"]["bells"] = model["lam"].get("bells", lam_bj)
        markets += self._player_markets(key, H, A, err, model)
        return {"key": key, "week": g.week, "home": H, "away": A,
                "neutral": getattr(g, "neutral_site_location", None) or "",
                "markets": markets, "model": model}

    def _player_markets(self, key: str, H: str, A: str, err, model: Dict) -> List[Dict]:
        """Props on each team's leading players. A player needs one game on
        record before the book prices her."""
        out = []
        for side, team in (("home", H), ("away", A)):
            pids = self.team_players(team)
            if not pids:
                continue
            def mean(pid, stat):
                return self.player_mean(pid, stat)[0]
            offense = [p for p in pids if self.players[p]["pos"] in OFFENSE]
            defense = [p for p in pids if self.players[p]["pos"] in DEFENSE]
            for pid in sorted([p for p in offense if self.regular(p, "apy")], key=lambda p: -mean(p, "apy"))[:2]:
                mu_p, sd_p = self.player_mean(pid, "apy")
                if mu_p < 15:
                    continue
                out.append(self._ou_player(key, pid, "player_yards", "all purpose yards", mu_p, sd_p, err, model))
                mu_j, sd_j = model["players"][f"{pid}|apy"]
                for stat, need, what in MILESTONES:
                    pm = 1 - _phi((need - 0.5 - mu_j) / sd_j)
                    fm = 1 - _phi((need - 0.5 - mu_p) / max(1.0, sd_p))
                    if fm < 0.03:
                        continue
                    pl = self.players[pid]
                    out.append(_market(key, "player_ms", f"{pl['name']} {what}", [
                        ("yes", "Yes", need - 0.5, pm), ("no", "No", need - 0.5, 1 - pm)],
                        fair=[fm, 1 - fm], side=f"{pid}|{stat}{need}",
                        extra={"player": pid, "player_name": pl["name"], "team": pl["team"], "stat": stat}))
            for pid in sorted(offense, key=lambda p: -mean(p, "tds"))[:3]:
                lam = max(0.01, mean(pid, "tds"))
                fp = 1 - math.exp(-lam)
                if fp < 0.08:
                    continue
                p = _expit(_logit(fp) + err("player_td", PROB_ERROR))
                name = self.players[pid]["name"]
                model["players"][f"{pid}|td"] = -math.log(max(1e-6, 1 - p))
                out.append(_market(key, "player_td", f"{name} scores a touchdown", [
                    ("yes", "Yes", None, p), ("no", "No", None, 1 - p)], fair=[fp, 1 - fp], side=pid,
                    extra={"player": pid, "player_name": name, "team": team}))
                # Milestone: two or more touchdowns, from the same scoring rate.
                lam_j = -math.log(max(1e-6, 1 - p))
                p2 = 1 - math.exp(-lam_j) * (1 + lam_j)
                f2 = 1 - math.exp(-lam) * (1 + lam)
                if f2 >= 0.03:
                    out.append(_market(key, "player_td2", f"{name} 2+ touchdowns", [
                        ("yes", "Yes", None, p2), ("no", "No", None, 1 - p2)], fair=[f2, 1 - f2], side=pid,
                        extra={"player": pid, "player_name": name, "team": team}))
            kp = sorted([p for p in offense if self.throws(p)], key=lambda p: -mean(p, "kpy"))[:1]
            for pid in kp:
                mu_p, sd_p = self.player_mean(pid, "kpy")
                if mu_p >= 40:
                    out.append(self._ou_player(key, pid, "player_kp", "kick pass yards", mu_p, sd_p, err, model))
            for pid in sorted([p for p in defense if self.regular(p, "tackles")], key=lambda p: -mean(p, "tackles"))[:1]:
                mu_p, sd_p = self.player_mean(pid, "tackles")
                if mu_p >= 2:
                    out.append(self._ou_player(key, pid, "player_tackles", "tackles", mu_p, sd_p, err, model))
        return out

    def _ou_player(self, key, pid, kind, what, mu_p, sd_p, err, model) -> Dict:
        stat = {"player_yards": "apy", "player_kp": "kpy", "player_tackles": "tackles"}[kind]
        pl = self.players[pid]
        mu_j = max(0.5, mu_p + err(kind, LINE_ERROR))
        line = math.floor(mu_j) + 0.5
        sd_p = max(1.0, sd_p)
        p = 1 - _phi((line - mu_j) / sd_p)
        fp = 1 - _phi((line - mu_p) / sd_p)
        model["players"][f"{pid}|{stat}"] = [mu_j, sd_p]
        return _market(key, kind, f"{pl['name']} {what}", [
            ("over", f"Over {line:g}", line, p), ("under", f"Under {line:g}", line, 1 - p)],
            fair=[fp, 1 - fp], side=pid, extra={"player": pid, "player_name": pl["name"], "team": pl["team"],
                                                "stat": stat})

    def _boosts(self, games: List[Dict], week: int) -> List[Dict]:
        """This week's boosted prices: a long shot, a player and a total,
        each paying 30 percent more than its posted price. A boost is the
        book's advertising: most still keep some margin, a few give it away."""
        rng = _stable_rng(self.seed, "boost", week)
        pools = {"dog": [], "player": [], "total": []}
        for g in games:
            for m in g["markets"]:
                if m["kind"] == "moneyline":
                    dog = max(m["options"], key=lambda o: o["odds"])
                    if 2.2 <= dog["odds"] <= 6:
                        pools["dog"].append((g, m, dog))
                elif m["kind"] == "player_td":
                    pools["player"].append((g, m, m["options"][0]))
                elif m["kind"] == "total":
                    pools["total"].append((g, m, m["options"][0]))
        out = []
        for i, (pool, title) in enumerate((("dog", "Upset Special"), ("player", "Scorer Boost"),
                                           ("total", "Points Boost"))):
            if not pools[pool] or len(out) >= BOOSTS_PER_WEEK:
                continue
            g, m, o = rng.choice(pools[pool])
            boosted = round(1 + (o["odds"] - 1) * (1 + BOOST), 3)
            out.append({"id": i + 1, "title": title, "market": m["id"], "sel": o["sel"],
                        "label": option_label(m, o),
                        "matchup": f"{g['away']} at {g['home']}", "was": o["odds"], "odds": boosted,
                        "was_american": o["american"], "american": american(boosted),
                        "edge": round(o["fair_p"] * boosted - 1, 3)})
        return out

    # ── the report ──
    def report(self, current_week: int) -> List[Dict]:
        """Sharpness of each finished stretch, revealed."""
        rows = []
        cur = self.segment(current_week)
        for seg in range(0, min(cur, 30)):
            rows.append({"weeks": f"{seg * SEGMENT_WEEKS + 1} to {seg * SEGMENT_WEEKS + SEGMENT_WEEKS}",
                         "families": [{"family": FAMILY_LABEL[f], "value": self.sharpness(f, seg),
                                       "label": self.sharpness_label(self.sharpness(f, seg))}
                                      for f in FAMILY_LABEL]})
        return rows


def _signed(x: float) -> str:
    return ("+%g" % x) if x > 0 else ("%g" % x)


def _count_line(lam: float) -> float:
    best, gap = 0.5, 2.0
    for k in range(0, 60):
        line = k + 0.5
        g = abs(_poisson_over(lam, line) - 0.5)
        if g < gap:
            best, gap = line, g
    return best


def _lam_for(p_over: float, line: float) -> float:
    """The Poisson mean whose chance of going over `line` is `p_over`."""
    lo, hi = 0.01, 60.0
    for _ in range(50):
        mid = (lo + hi) / 2
        if _poisson_over(mid, line) < p_over:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def player_line(row: Dict) -> Dict[str, float]:
    """A player's game in the stats the book follows."""
    return {"apy": float(row.get("all_purpose_yards", 0) or 0),
            "tds": float(row.get("tds", 0) or 0),
            "kpy": float(row.get("kick_pass_passing_yards", 0) or 0),
            "tackles": float(row.get("tackles", 0) or 0)}


def find_player(fr: Dict, pid: str) -> Optional[Dict]:
    for side in ("home", "away"):
        for row in (fr.get("player_stats") or {}).get(side) or []:
            if row.get("player_id") == pid:
                return row
    return None


def _market(key: str, kind: str, label: str, options, fair, side: str = "",
            extra: Optional[Dict] = None) -> Dict:
    probs = [o[3] for o in options]
    z = sum(probs)
    probs = [p / z for p in probs]
    prices = _price(probs, MARGIN[kind])
    mid = f"{key}|{kind}" + (f"|{side}" if side else "")
    # The label as it reads after a comma in a sentence. Labels that open
    # with a team or player name keep their capital.
    named = kind == "team_total" or kind.startswith("player")
    phrase = label if named else label[0].lower() + label[1:]
    return {"id": mid, "kind": kind, "family": FAMILY_OF[kind], "label": label, "phrase": phrase, "side": side,
            **(extra or {}),
            "options": [{"sel": o[0], "label": o[1], "line": o[2], "odds": prices[i],
                         "american": american(prices[i]), "book_p": round(probs[i], 4),
                         "fair_p": round(fair[i], 4)}
                        for i, o in enumerate(options)]}


# ── what happened in a game ──────────────────────────────────────────────────

def game_counts(fr: Dict) -> Dict:
    stats = fr.get("stats") or {}
    if not stats:
        return {}
    h, a = stats.get("home") or {}, stats.get("away") or {}

    def both(k):
        if k not in h and k not in a:
            return None
        return float(h.get(k, 0) or 0) + float(a.get(k, 0) or 0)

    snap = both("drop_kicks_made")
    free = both("free_kicks_made")
    ref = fr.get("referee") or {}
    return {"bells": both("bells"), "pindowns": both("pindowns"), "discounts": both("discounts"),
            "touchdowns": both("touchdowns"),
            "snap_kicks": None if snap is None else snap + (free or 0),
            "flags": float(ref["flags_thrown"]) if ref.get("flags_thrown") is not None else None}


def first_score_kind(fr: Dict) -> Optional[str]:
    prev = 0.0
    for p in fr.get("play_by_play") or []:
        tot = float(p.get("home_score", 0) or 0) + float(p.get("away_score", 0) or 0)
        if tot > prev:
            return _kind_for_points(tot - prev)
        prev = tot
    fs = fr.get("final_score") or {}
    tot = float((fs.get("home") or {}).get("score", 0) or 0) + float((fs.get("away") or {}).get("score", 0) or 0)
    return _kind_for_points(tot) if tot > 0 and not fr.get("play_by_play") else None


def _kind_for_points(pts: float) -> Optional[str]:
    for kind, _, value in FIRST_SCORE:
        if abs(pts - value) < 1e-6:
            return kind
    return None


def settle_leg(leg: Dict, fr: Dict, home_score: float, away_score: float) -> str:
    """'won', 'lost', 'push' or 'void' for one selection."""
    kind, sel, line = leg["kind"], leg["sel"], leg.get("line")
    margin, total = home_score - away_score, home_score + away_score
    if kind == "moneyline":
        if margin == 0:
            return "push"
        winner = leg["home"] if margin > 0 else leg["away"]
        return "won" if sel == winner else "lost"
    if kind in ("spread", "alt_spread"):
        cover = margin + line if sel == "home" else -margin + line
        return "won" if cover > 0 else "lost" if cover < 0 else "push"
    if kind == "alt_total":
        return _ou("over" if sel == "over" else "under", total, line)
    if kind in ("total", "team_total"):
        value = total if kind == "total" else (home_score if leg.get("side") == "home" else away_score)
        return _ou(sel, value, line)
    if kind == "half_point":
        half = (total * 2) % 2 == 1
        return "won" if (sel == "yes") == half else "lost"
    counts = game_counts(fr)
    if kind in ("bells", "touchdowns", "snap_kicks", "flags"):
        v = counts.get(kind)
        return "void" if v is None else _ou(sel, v, line)
    if kind in ("pindown", "discount"):
        v = counts.get(kind + "s")
        return "void" if v is None else ("won" if (sel == "yes") == (v > 0) else "lost")
    if kind == "first_score":
        first = first_score_kind(fr)
        if first is None:
            return "void" if total > 0 else "lost"
        return "won" if sel == first else "lost"
    if kind in ("player_yards", "player_kp", "player_tackles", "player_td", "player_td2", "player_ms"):
        row = find_player(fr, leg.get("player") or leg.get("side"))
        if row is None or not (row.get("offensive_snaps") or row.get("defensive_snaps")):
            return "void"     # did not play
        vals = player_line(row)
        if kind == "player_td":
            return "won" if (sel == "yes") == (vals["tds"] > 0) else "lost"
        if kind == "player_td2":
            return "won" if (sel == "yes") == (vals["tds"] >= 2) else "lost"
        if kind == "player_ms":
            return "won" if (sel == "yes") == (vals[leg.get("stat") or "apy"] > line) else "lost"
        return _ou(sel, vals[leg.get("stat") or {"player_yards": "apy", "player_kp": "kpy",
                                                   "player_tackles": "tackles"}[kind]], line)
    if kind in ("overturn", "challenge"):
        ref = fr.get("referee") or {}
        if not ref.get("replay_review"):
            return "void"
        hit = bool(ref.get("overturned_calls" if kind == "overturn" else "challenged_calls"))
        return "won" if (sel == "yes") == hit else "lost"
    return "void"


def _ou(sel: str, value: float, line: float) -> str:
    if value == line:
        return "push"
    return "won" if (sel == "over") == (value > line) else "lost"


# ── the season's games ───────────────────────────────────────────────────────

def all_games(season) -> List:
    games = list(getattr(season, "schedule", []) or [])
    games += [bg.game for bg in (getattr(season, "bowl_games", []) or [])]
    games += list(getattr(season, "playoff_bracket", []) or [])
    return games


def next_games(season) -> Tuple[Optional[int], List]:
    """The next unplayed week's games with both teams known."""
    pending = [g for g in all_games(season)
               if not g.completed and g.home_team and g.away_team
               and not str(g.home_team).startswith("TBD") and not str(g.away_team).startswith("TBD")]
    if not pending:
        return None, []
    week = min(g.week for g in pending)
    return week, [g for g in pending if g.week == week]


def find_game(season, key: str):
    for g in all_games(season):
        if game_key(g) == key:
            return g
    return None


def option_label(m: Dict, o: Dict) -> str:
    if m["kind"] == "moneyline":
        return f"{o['label']} to win"
    if m["kind"] in ("player_td",):
        return m["label"] if o["sel"] == "yes" else f"{m.get('player_name', '')} does not score"
    if m["kind"] in ("player_td2", "player_ms"):
        return m["label"] if o["sel"] == "yes" else f"No, {m['phrase']}"
    return f"{o['label']}, {m.get('phrase') or m['label']}"


def _next_half(x: float) -> float:
    """The smallest score above x. Scores move in half points (a bell is 0.5)."""
    return math.floor(x * 2) / 2 + 0.5


def _prev_half(x: float) -> float:
    """The largest score below x."""
    return math.ceil(x * 2) / 2 - 0.5


_COUNT_NOUN = {"bells": "bells", "touchdowns": "touchdowns", "snap_kicks": "snap kicks and free kicks made",
               "flags": "flags thrown"}


def explain(m: Dict, o: Dict, home: str, away: str) -> str:
    """One line that says exactly when a selection wins, for the bet slip."""
    k, s, line = m["kind"], o["sel"], o.get("line")
    g = lambda x: f"{x:g}"
    if k == "moneyline":
        return f"Wins if {s} wins. A tie returns your stake."
    if k in ("spread", "alt_spread"):
        team = home if s == "home" else away
        if line < 0:
            return f"Wins if {team} wins by {g(_next_half(-line))}+ points"
        lose = _prev_half(line)
        return f"Wins if {team} wins or ties" if lose <= 0 else f"Wins if {team} wins, or loses by {g(lose)} or less"
    if k in ("total", "team_total", "alt_total"):
        who = "the combined score is" if k != "team_total" else f"{home if m.get('side') == 'home' else away} scores"
        if s == "over":
            return f"Wins if {who} {g(_next_half(line))}+ points"
        return f"Wins if {who} {g(_prev_half(line))} points or fewer"
    if k in _COUNT_NOUN:
        noun = _COUNT_NOUN[k]
        if s == "over":
            return f"Wins if the game has {math.ceil(line)}+ {noun}"
        return f"Wins if the game has {math.floor(line)} or fewer {noun}"
    if k in ("pindown", "discount"):
        what = "a pindown" if k == "pindown" else "a discount (a return for a touchdown)"
        return f"Wins if {'either' if s == 'yes' else 'neither'} team scores {what}"
    if k == "half_point":
        return "Wins if the combined score ends in .5" if s == "yes" else "Wins if the combined score is a whole number"
    if k == "first_score":
        name = o["label"].split(" (")[0]
        return f"Wins if the game's first score is a {name[0].lower() + name[1:]}"
    if k in ("overturn", "challenge"):
        what = "a call is overturned on review" if k == "overturn" else "a coach throws a challenge"
        if s == "no":
            what = "no call is overturned on review" if k == "overturn" else "no coach throws a challenge"
        return f"Wins if {what}. Void if the game has no replay review."
    name = m.get("player_name") or ""
    if k == "player_td":
        return (f"Wins if {name} scores a touchdown" if s == "yes"
                else f"Wins if {name} doesn't score a touchdown") + ". Void if she doesn't play."
    if k == "player_td2":
        return (f"Wins if {name} scores 2+ touchdowns" if s == "yes"
                else f"Wins if {name} scores 1 touchdown or none") + ". Void if she doesn't play."
    if k == "player_ms":
        n = math.ceil(line)
        return (f"Wins if {name} has {n}+ all purpose yards" if s == "yes"
                else f"Wins if {name} has {n - 1} all purpose yards or fewer") + ". Void if she doesn't play."
    if k in ("player_yards", "player_kp", "player_tackles"):
        what = m["label"][len(name):].strip() if name and m["label"].startswith(name) else m["label"]
        n = math.ceil(line) if s == "over" else math.floor(line)
        return f"Wins if {name} has {n}{'+' if s == 'over' else ' or fewer'} {what}. Void if she doesn't play."
    return ""


def leg_from(board: Dict, market_id: str, sel: str) -> Optional[Dict]:
    for g in board["games"]:
        for m in g["markets"]:
            if m["id"] != market_id:
                continue
            for o in m["options"]:
                if o["sel"] == sel:
                    return {"game": g["key"], "home": g["home"], "away": g["away"],
                            "week": g["week"], "market": m["id"], "kind": m["kind"],
                            "family": m["family"], "side": m["side"], "sel": sel,
                            "line": o["line"], "odds": o["odds"], "book_p": o["book_p"],
                            "fair_p": o["fair_p"], "player": m.get("player"), "stat": m.get("stat"),
                            "team": m.get("team"),
                            "label": option_label(m, o),
                            "matchup": f"{g['away']} at {g['home']}"}
    return None
