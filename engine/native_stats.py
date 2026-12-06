"""Stats built from Viperball's own rules.

A team gets six downs to gain 20 yards. These numbers come straight from
that rule and from the game's other parts (snap kicks, lateral chains,
punts and pindowns), counted from the play by play. Nothing here is
estimated or split among players: each number counts something that
happened.

Team stats, per game:
  series                 sets of six downs the offense started
  series_converted       sets that gained the 20 yards or scored a touchdown
  conversion_rate        series_converted / series, in percent
  downs_per_conversion   the average down a converted set was gained on
                         (fewer means the offense moves faster)
  sixth_down             what the offense did on 6th down and how it went:
                         went for it (and converted), snap kicked (made),
                         place kicked (made) or punted
  snap_kick_points_per_try  points scored per snap kick attempt
  lateral_chains, lateral_chain_yards, lateral_chains_lost,
  yards_per_chain, chain_loss_rate
  punts_flipped, field_flip_per_punt
                         how far the other team's next start sits from the
                         spot of the punt, in the punting team's yards

Player stats, per game:
  conversions   touches that gained the 20 yards or scored, ending the set
  stops         plays that ended the other team's set with the ball changing
                hands: the tackle on a turnover on downs, or a takeaway
"""

from collections import defaultdict

CONVERTED = ("first_down", "touchdown")
TAKEAWAYS = ("fumble", "kick_pass_intercepted", "lateral_intercepted", "interception_mark")
KICK_TRIES = {"drop_kick": "snap_kick", "place_kick": "place_kick"}
GO_TYPES = ("run", "kick_pass", "lateral_chain", "trick_play")


def _offense(play):
    return play.get("snap_possession") or play.get("possession")


def _series(plays):
    """Split the play by play into sets of downs: a set starts on 1st down
    and runs until the next 1st down or until the other team snaps."""
    out, cur = [], None
    for p in plays:
        side = _offense(p)
        if p.get("play_type") in ("kneel",):
            cur = None
            continue
        prev = cur["plays"][-1] if cur and cur["plays"] else None
        new_set = (cur is None or side != cur["side"]
                   or (p.get("down") == 1 and prev is not None
                       and (prev.get("down") != 1 or prev.get("result") in CONVERTED)))
        if new_set:
            if p.get("down") != 1:
                cur = None
                continue
            cur = {"side": side, "plays": []}
            out.append(cur)
        cur["plays"].append(p)
    return out


def team_native_stats(plays, side):
    """The series, 6th down, snap kick, lateral chain and punt numbers for
    one side of one game, from the play by play dicts."""
    sets = [s for s in _series(plays) if s["side"] == side]
    converted = [s for s in sets if any(p.get("result") in CONVERTED for p in s["plays"])]
    downs = [next(p["down"] for p in s["plays"] if p.get("result") in CONVERTED) for s in converted]

    sixth = {"plays": 0, "went_for_it": 0, "converted": 0, "snap_kick": 0, "snap_kick_made": 0,
             "place_kick": 0, "place_kick_made": 0, "punt": 0}
    snap_tries = snap_made = 0
    chains = chain_yards = chains_lost = 0
    flips = []
    for i, p in enumerate(plays):
        if _offense(p) != side:
            continue
        ptype, result = p.get("play_type"), p.get("result")
        if ptype == "drop_kick":
            snap_tries += 1
            snap_made += result == "successful_kick"
        if ptype == "lateral_chain":
            chains += 1
            chain_yards += p.get("yards") or 0
            chains_lost += result in ("lateral_intercepted", "fumble")
        if ptype == "punt" and result not in ("blocked_punt",):
            nxt = next((q for q in plays[i + 1:] if q.get("play_type") != "penalty"), None)
            if nxt is not None and _offense(nxt) not in (None, side):
                flips.append((100 - (nxt.get("field_position") or 0)) - (p.get("field_position") or 0))
        if p.get("down") == 6 and ptype != "penalty":
            sixth["plays"] += 1
            if ptype in GO_TYPES:
                sixth["went_for_it"] += 1
                sixth["converted"] += result in CONVERTED
            elif ptype in KICK_TRIES:
                kind = KICK_TRIES[ptype]
                sixth[kind] += 1
                sixth[kind + "_made"] += result == "successful_kick"
            elif ptype == "punt":
                sixth["punt"] += 1

    n = len(sets)
    return {
        "series": n,
        "series_converted": len(converted),
        "conversion_rate": round(100.0 * len(converted) / n, 1) if n else 0.0,
        "downs_per_conversion": round(sum(downs) / len(downs), 2) if downs else 0.0,
        "sixth_down": sixth,
        "snap_kick_tries": snap_tries,
        "snap_kick_points_per_try": round(5.0 * snap_made / snap_tries, 2) if snap_tries else 0.0,
        "lateral_chains": chains,
        "lateral_chain_yards": chain_yards,
        "lateral_chains_lost": chains_lost,
        "yards_per_chain": round(chain_yards / chains, 1) if chains else 0.0,
        "chain_loss_rate": round(100.0 * chains_lost / chains, 1) if chains else 0.0,
        "punts_flipped": len(flips),
        "field_flip_per_punt": round(sum(flips) / len(flips), 1) if flips else 0.0,
    }


def player_credits(plays):
    """Conversions and stops per player, keyed by (side, player label)."""
    credit = defaultdict(lambda: {"conversions": 0, "stops": 0})
    for s in _series(plays):
        last = s["plays"][-1]
        for p in s["plays"]:
            if p.get("result") in CONVERTED and p.get("players"):
                credit[(s["side"], p["players"][-1])]["conversions"] += 1
                break
        else:
            result = last.get("result")
            if result == "turnover_on_downs" or result in TAKEAWAYS:
                defenders = last.get("defenders") or []
                if defenders:
                    other = "away" if s["side"] == "home" else "home"
                    credit[(other, defenders[0])]["stops"] += 1
    return credit
