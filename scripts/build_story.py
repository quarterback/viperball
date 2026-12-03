"""Build the data for "The Ninth Point", the interactive championship film
(stats_site/static/story/).

Every outcome in the film is played by the real engine. A championship is
simulated from a fixed seed with the stored rosters and coaching staffs;
at each of the visitor's choices the same game is replayed with that one
decision forced, and the engine plays the rest of the game for real.
Replays are deterministic up to the forced snap, which the script checks.

    PYTHONHASHSEED=0 python scripts/build_story.py            # writes story.json
    PYTHONHASHSEED=0 python scripts/build_story.py --search   # look for a seed

Decision points:
  D1  "Call the play": Yale's first snap on downs 1 to 3 in the third
      quarter. Power run, kick pass or lateral chain (select_play_family).
  D2  "Follow a player": a point of view, not a change to the game.
  D3  "Change the call": the head coach's last 6th down call in the fourth
      quarter of a close game (engine/game_management.py, GameManager
      .sixth_down), in each D1 branch. Every option the coach weighed can
      be forced (select_kick_decision).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from engine.game_engine import (PlayFamily, PlayType, ViperballEngine,  # noqa: E402
                                load_team_from_json)
from engine.season import load_coaching_staffs_from_directory  # noqa: E402

OUT = ROOT / "stats_site" / "static" / "story" / "story.json"
HERO = "yale"
D1_OPTIONS = {"power": PlayFamily.POWER, "kick_pass": PlayFamily.KICK_PASS,
              "lateral": PlayFamily.LATERAL_SPREAD}
D3_TYPES = {"go": None, "drop_kick": PlayType.DROP_KICK,
            "place_kick": PlayType.PLACE_KICK, "punt": PlayType.PUNT}


def load(school):
    team = load_team_from_json(str(ROOT / "data" / "teams" / f"{school}.json"), fresh=False)
    return team


def play(opp, seed, force_family=None, force_kick=None, hero_home=True):
    """One championship game. force_family=(play_number, PlayFamily);
    force_kick=(play_number, PlayType or None for go)."""
    random.seed(seed)
    staffs = load_coaching_staffs_from_directory(str(ROOT / "data" / "teams"))
    hero, other = load(HERO), load(opp)
    home, away = (hero, other) if hero_home else (other, hero)
    eng = ViperballEngine(home, away, seed=seed, neutral_site=True, is_playoff=True,
                          home_coaching=staffs.get(home.name), away_coaching=staffs.get(away.name),
                          weather="clear")
    if force_family:
        def pick(formation="split", _o=eng.select_play_family, _t=force_family[0], _f=force_family[1]):
            if eng.state.play_number == _t:
                return _f
            return _o(formation)
        eng.select_play_family = pick
    if force_kick:
        def decide(_o=eng.select_kick_decision, _t=force_kick[0], _k=force_kick[1]):
            if eng.state.play_number == _t:
                return _k
            return _o()
        eng.select_kick_decision = decide
        if force_kick[1] is None:
            # Going for it: no kick on this snap, whatever the play call says.
            def no_kick(formation="split", _o=eng.select_play_family, _t=force_kick[0]):
                fam = _o(formation)
                if eng.state.play_number == _t and fam in (PlayFamily.SNAP_KICK, PlayFamily.FIELD_GOAL,
                                                           PlayFamily.PUNT, PlayFamily.TERRITORY_KICK):
                    return PlayFamily.KICK_PASS
                return fam
            eng.select_play_family = no_kick
    return eng.simulate_game(), eng


def side_of(eng, school_name):
    return "home" if eng.home_team.name == school_name else "away"


def d1_point(result, hero_side):
    for p in result["play_by_play"]:
        if (p.get("quarter") == 3 and p.get("possession") == hero_side and (p.get("down") or 9) <= 3
                and p.get("play_type") not in ("penalty", "kneel", "punt", "drop_kick", "place_kick")
                and 25 <= (p.get("field_position") or 0) <= 75):
            return p
    return None


def d3_point(result, hero="home", window=480, min_q=4):
    """The last scoring decision of a close fourth quarter: a 6th down the
    head coach weighed (GameManager.sixth_down, with the engine's own win
    chances), or a scoring kick on an earlier down, where the alternative is
    to keep driving. Returns a dict like the game management log entry."""
    gm = result.get("game_management") or {}
    best = None
    for e in gm.get("log", []):
        if e.get("kind") == "sixth_down" and e.get("q", 0) >= min_q and e.get("t", 999) <= window \
                and len(e.get("win") or {}) >= 2 and e.get("side") == hero:
            best = dict(e)
    for p in result["play_by_play"]:
        if (p.get("quarter") or 0) < min_q or (
                (p.get("quarter") or 0) >= 4 and (p.get("time_remaining") or 999) > window):
            continue
        if p.get("possession") != hero:
            continue
        if p.get("play_type") not in ("drop_kick", "place_kick") or (p.get("down") or 6) >= 6:
            continue
        side = p.get("possession")
        # The score before the kick: the previous play's.
        idx = result["play_by_play"].index(p)
        prev = result["play_by_play"][idx - 1] if idx else p
        lead = (prev.get("home_score") or 0) - (prev.get("away_score") or 0)
        lead = lead if side == "home" else -lead
        if abs(lead) > 9:
            continue
        if best is None or p["play_number"] > best["play"]:
            best = {"kind": "early_kick", "side": side, "q": p["quarter"], "t": p["time_remaining"],
                    "play": p["play_number"], "choice": p["play_type"],
                    "win": {p["play_type"]: None, "go": None}, "lead_before": lead}
    return best


def margin(result):
    fs = result["final_score"]
    return abs(fs["home"]["score"] - fs["away"]["score"])


def search(opps, seeds):
    for opp in opps:
        for seed in seeds:
            base, eng = play(opp, seed)
            hs = side_of(eng, eng.home_team.name if HERO == "yale" and "Yale" in eng.home_team.name else eng.away_team.name)
            if margin(base) > 9:
                continue
            p1 = d1_point(base, hs)
            if not p1:
                continue
            ok, finals = True, []
            for key, fam in D1_OPTIONS.items():
                r, _ = play(opp, seed, force_family=(p1["play_number"], fam))
                d3 = d3_point(r)
                if not d3:
                    ok = False
                    break
                finals.append((key, r["final_score"]["home"]["score"], r["final_score"]["away"]["score"],
                               d3["side"], d3["choice"], round(d3["late_weight"], 2)))
            if ok:
                print(opp, seed, "base", base["final_score"]["home"]["score"], base["final_score"]["away"]["score"], finals)


# ── the story data ─────────────────────────────────────────────────────

SEED, OPP = 23, "oregon"
COLORS = {"yale": ["#0f4d92", "#ffffff"], "oregon": ["#154733", "#fee123"]}
TAG_ROLE = {"ZB": "Zeroback", "VP": "Viper", "HB": "Halfback", "WB": "Wingback", "SB": "Slotback",
            "OL": "Offensive Line", "DL": "Defensive Line", "KP": "Keeper", "CC": "Concierge",
            "UB": "Upback", "SE": "Split End", "RV": "Rover", "WM": "Wide Monitor", "SG": "Seagull"}


def _tagname(label):
    from stats_site.play_text import split
    return split(label)


def compact(p, names):
    """One play, small enough to ship and rich enough to stage in 3D."""
    from stats_site.play_text import one
    sl = p.get("snap_lineup") or {}
    w = p.get("width") or {}
    dc = p.get("defensive_call") or {}
    text = one(p, names)
    head = ""
    if isinstance(text, (list, tuple)):
        head, text = (str(text[0] or ""), " ".join(str(t) for t in text[1:] if t)) if len(text) > 1 else ("", str(text[0]))
    return {
        "n": p.get("play_number"), "q": p.get("quarter"), "t": p.get("time_remaining"),
        "pos": "h" if p.get("possession") == "home" else "a",
        "snap": "h" if (p.get("snap_possession") or p.get("possession")) == "home" else "a",
        "dn": p.get("down"), "ytg": p.get("yards_to_go"), "fp": p.get("field_position"),
        "type": p.get("play_type"), "fam": p.get("play_family"), "sub": p.get("kick_pass_subfamily"),
        "yds": p.get("yards"), "res": p.get("result"), "lat": p.get("laterals") or 0,
        "hd": head, "txt": text or p.get("description", ""),
        "sh": p.get("home_score"), "sa": p.get("away_score"),
        "pl": [_tagname(x) for x in (p.get("players") or [])][:4],
        "df": [_tagname(x) for x in (p.get("defenders") or [])][:3],
        "x0": w.get("snap_x"), "x1": w.get("end_x"),
        "spread": w.get("defenders"), "form": p.get("formation"),
        "align": dc.get("alignment"), "blitz": dc.get("blitz"), "rush": dc.get("intended_rushers"),
        "pers": sl.get("personnel"), "wm": sl.get("wide_monitor_depth"), "rv": sl.get("rover_depth"),
        "front": dc.get("front_reason"), "cover": dc.get("coverage_reason"),
    }


def lineup(p):
    sl = p.get("snap_lineup") or {}
    return {"off": [[*_tagname(k), v] for k, v in (sl.get("offense_roles") or {}).items()],
            "def": [[*_tagname(k), v] for k, v in (sl.get("defense_roles") or {}).items()],
            "wm": sl.get("wide_monitor_depth"), "rv": sl.get("rover_depth"),
            "pers": sl.get("personnel"), "flex": sl.get("flex_alignment")}


def win_series(result, hero):
    """Hero win chance before every snap, from the head coach's own model
    (engine/game_management.win_chance)."""
    from engine.game_management import win_chance
    out = []
    prev = (0.0, 0.0)
    for p in result["play_by_play"]:
        # Before the snap: the score as it stood (a play's score is after it),
        # the side with the ball and its own yard line.
        q, t = p.get("quarter") or 1, p.get("time_remaining") or 0
        left = t + max(0, 4 - q) * 600
        lead = prev[0] - prev[1]
        lead = lead if hero == "home" else -lead
        n = int(left / 100)
        has = (p.get("possession") == hero)
        fp = p.get("field_position") or 25
        own = ([fp] if has else []) + [25] * (n // 2)
        opp = ([] if has else [fp]) + [25] * ((n + 1) // 2 if has else n // 2)
        out.append(round(win_chance(lead, own[:6], opp[:6]), 3))
        prev = (p.get("home_score") or 0, p.get("away_score") or 0)
    return out


def player_line(result, side, name):
    for p in result["player_stats"][side]:
        if p.get("name") == name:
            keys = ("touches", "yards", "rushing_yards", "kick_pass_receiving_yards", "kick_passes_thrown",
                    "kick_passes_completed", "kick_pass_passing_yards", "tds", "tackles", "sacks",
                    "kick_pass_ints", "marks", "wpa", "laterals_thrown", "kick_att", "kick_made")
            return {k: p.get(k) for k in keys if p.get(k) not in (None, 0, 0.0)}
    return {}


def build():
    from stats_site.play_text import one  # noqa: F401  (import check)
    base, eng = play(OPP, SEED)
    hero = side_of(eng, eng.home_team.name if "Yale" in eng.home_team.name else eng.away_team.name)
    other = "away" if hero == "home" else "home"
    names = {"home": eng.home_team.name, "away": eng.away_team.name}
    staffs = load_coaching_staffs_from_directory(str(ROOT / "data" / "teams"))
    pbp = base["play_by_play"]
    p1 = d1_point(base, hero)
    i1 = next(i for i, p in enumerate(pbp) if p is p1)

    def team(side, school):
        t = eng.home_team if side == "home" else eng.away_team
        st = staffs.get(t.name, {})
        hc = st.get("head_coach")
        return {"side": side, "name": t.name, "mascot": t.mascot, "abbr": getattr(t, "abbreviation", t.name[:4].upper()),
                "colors": COLORS[school], "offense": t.offense_style, "defense": t.defense_style,
                "coach": f"{hc.first_name} {hc.last_name}" if hc else "",
                "coach_profile": ({"instincts": hc.instincts, "composure": hc.composure,
                                   "risk": (hc.personality_sliders or {}).get("risk_tolerance"),
                                   "adaptability": (hc.personality_sliders or {}).get("adaptability")}
                                  if hc else {})}

    def plays(result, a, b=None):
        return [compact(p, names) for p in result["play_by_play"][a:b]]

    # D1: the formation the visitor examines is the defense on that snap.
    d1 = {"n": p1["play_number"], "play": compact(p1, names), "lineup": lineup(p1),
          "coordinator": p1.get("play_family"), "options": {}}
    branches = {}
    keys = list(D1_OPTIONS) + ["coordinator"]
    for key in keys:
        if key == "coordinator":
            r, e = base, eng
        else:
            r, e = play(OPP, SEED, force_family=(p1["play_number"], D1_OPTIONS[key]))
        # Deterministic up to the forced snap.
        pre = [p.get("description") for p in r["play_by_play"][:i1]]
        assert pre == [p.get("description") for p in pbp[:i1]], key
        d3 = d3_point(r, hero) or d3_point(r, hero, window=600, min_q=3)
        rp = r["play_by_play"]
        i3 = next(i for i, p in enumerate(rp) if p.get("play_number") == d3["play"])
        p3 = rp[i3]
        endings = {}
        for opt in d3["win"]:
            kind = D3_TYPES.get(opt)
            if opt not in D3_TYPES:
                continue
            if opt == d3["choice"]:
                rr = r
            else:
                rr, _ = play(OPP, SEED, force_family=None if key == "coordinator" else (p1["play_number"], D1_OPTIONS[key]),
                             force_kick=(d3["play"], kind))
                pre3 = [p.get("description") for p in rr["play_by_play"][:i3]]
                assert pre3 == [p.get("description") for p in rp[:i3]], (key, opt)
            fs = rr["final_score"]
            endings[opt] = {"plays": plays(rr, i3), "final": [fs["home"]["score"], fs["away"]["score"]],
                            "win": win_series(rr, hero)[i3:]}
        gm = r.get("game_management") or {}
        branches[key] = {
            "plays": plays(r, i1, i3), "win": win_series(r, hero)[i1:i3],
            "d3": {"n": d3["play"], "side": "h" if d3["side"] == "home" else "a", "play": compact(p3, names),
                   "lineup": lineup(p3), "choice": d3["choice"], "win": d3["win"], "oc": d3.get("oc"),
                   "stc": d3.get("stc"), "late_weight": d3.get("late_weight"),
                   "kind": d3.get("kind"), "lead_before": d3.get("lead_before")},
            "endings": endings,
            "objectives": {("h" if s == "home" else "a"): v for s, v in (gm.get("objective_changes") or {}).items()},
            "decisions": {("h" if s == "home" else "a"): v for s, v in (gm.get("decisions") or {}).items()},
        }
        d1["options"][key] = {"final": [r["final_score"]["home"]["score"], r["final_score"]["away"]["score"]]}

    # D2: three players to follow, from the game as played.
    def star(side, roles, key):
        pool = [p for p in base["player_stats"][side] if p.get("position") in roles]
        return max(pool, key=lambda p: p.get(key) or 0) if pool else None
    follow = []
    for side, roles, key, why in ((hero, ("Viper", "Zeroback", "Halfback", "Wingback", "Slotback", "Split End", "Upback"), "wpa", "the Yale ball carrier the game runs through"),
                                  (other, ("Viper", "Zeroback", "Halfback", "Wingback", "Slotback", "Split End", "Upback"), "wpa", "Oregon's most dangerous player"),
                                  (hero, ("Rover", "Wide Monitor", "Defensive Line"), "tackles", "the Yale defender in the middle of everything")):
        s = star(side, roles, key)
        if s:
            follow.append({"side": "h" if side == "home" else "a", "name": s["name"], "tag": s.get("tag"),
                           "position": s.get("position"), "why": why,
                           "lines": {k: player_line(b_r, side, s["name"]) for k, b_r in
                                     (("base", base),)}})
    for f in follow:
        side = "home" if f["side"] == "h" else "away"
        for key in keys:
            r = base if key == "coordinator" else play(OPP, SEED, force_family=(p1["play_number"], D1_OPTIONS[key]))[0]
            f["lines"][key] = player_line(r, side, f["name"])

    fs = base["final_score"]
    data = {
        "version": 1, "seed": SEED, "hero": "h" if hero == "home" else "a",
        "teams": {"h": team("home", HERO if hero == "home" else OPP), "a": team("away", OPP if hero == "home" else HERO)},
        "weather": base.get("weather_label") or base.get("weather"),
        "prologue": {"plays": plays(base, 0, i1), "win": win_series(base, hero)[:i1]},
        "d1": d1, "branches": branches, "follow": follow,
        "actual": {"final": [fs["home"]["score"], fs["away"]["score"]], "branch": "coordinator"},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), default=str))
    print("wrote", OUT, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", action="store_true")
    ap.add_argument("--opp", default="oregon")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if a.search:
        search([a.opp], range(1, 120))
    else:
        build()
