"""Paired defensive-loss calibration; run on the full engine, not the fast sim.

python scripts/benchmark_defensive_losses.py --games 40 --seed 20261128
Compare the two tuning levers separately. Accounting fixes remain enabled in
all arms. Whole-game matched outcomes include subsequent game-state changes.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine.game_engine import ViperballEngine, V2_ENGINE_CONFIG, load_team_from_json
from engine.coaching import CoachCard
from engine.team_installation import sync_installation, league_roster_profiles


def staff(prefix):
    return {role:CoachCard(coach_id=prefix+"-"+role,first_name="Study",last_name=role,
            age=47,gender="female",role=role,classification="scheme_master",
            instincts=76,leadership=72,composure=70,rotations=65,development=65,recruiting=65)
            for role in ("head_coach","oc","dc","stc")}


def measure(result):
    rows=defaultdict(Counter)
    for p in result["play_by_play"]:
        if (p.get("penalty") or {}).get("nullified") or p.get("result")=="penalty":
            continue
        typ=p.get("play_type")
        if typ not in ("run","lateral_chain","kick_pass","trick_play"):
            continue
        yards=p.get("yards",p.get("yards_gained",0))
        rush=p.get("rush_event") or {}
        side=p.get("snap_possession") or p.get("possession")
        other="away" if side=="home" else "home"
        defense=(result.get("game_plans",{}).get(other) or {}).get("base","unknown")
        for key in ("all",typ,typ+":"+str(p.get("play_family")),typ+":"+defense,
                    typ+":down"+str(p.get("down"))):
            row=rows[key]
            row.update(plays=1,yards=yards,negative=int(yards<0),zero=int(yards==0),
                       positive=int(yards>0),explosive=int(yards>=20),
                       sack=int(rush.get("outcome")=="sack"),
                       pressure=int(bool(rush.get("pressure"))),
                       safety=int(p.get("result")=="safety"),
                       turnover=int(p.get("result") in ("fumble","turnover_on_downs",
                          "lateral_intercepted","kick_pass_intercepted","int_return_td")))
    rows["game"].update(games=1,points=sum(result["final_score"][s]["score"] for s in ("home","away")))
    return rows


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--games",type=int,default=40)
    parser.add_argument("--seed",type=int,default=20261128)
    args=parser.parse_args()
    random.seed(args.seed)
    paths=sorted((ROOT/"data"/"teams").glob("*.json"))
    teams=[load_team_from_json(str(p),fresh=False) for p in paths]
    profiles=league_roster_profiles({t.name:t for t in teams})
    match_rng=random.Random(args.seed)
    pairs=[match_rng.sample(teams,2) for _ in range(args.games)]
    schemes=("fortress","rotation","blitz_pack","lockdown","swarm","drift")
    offenses=("ground_control","six_shooter","shock_and_awe","lateral_spread")
    arms={"baseline":(False,.55),"run_only":(True,.55),"sack_only":(False,.75),"combined":(True,.75)}
    previous={k:V2_ENGINE_CONFIG.get(k) for k in ("run_penetration_enabled","sack_rate_scale")}
    output={}
    try:
        for label,(penetration,scale) in arms.items():
            V2_ENGINE_CONFIG.update(run_penetration_enabled=penetration,sack_rate_scale=scale)
            totals=defaultdict(Counter)
            for i,(a,b) in enumerate(pairs):
                home,away=deepcopy(a),deepcopy(b)
                hs,aws=staff("h"),staff("a")
                for j,(team,st) in enumerate(((home,hs),(away,aws))):
                    team.defense_style=schemes[(i+j)%len(schemes)]
                    team.offense_style=offenses[(i+j)%len(offenses)]
                    team.installation=sync_installation({},team.name,st,team.offense_style,
                        team.defense_style,profiles[team.name],2026)
                game=ViperballEngine(home,away,seed=args.seed+i,home_coaching=hs,
                    away_coaching=aws,style_overrides={home.name:home.offense_style,away.name:away.offense_style},
                    weather="rain" if i%3==0 else "clear",neutral_site=True).simulate_game()
                for k,v in measure(game).items():
                    totals[k].update(v)
            output[label]={k:dict(v) for k,v in totals.items()}
    finally:
        for k,v in previous.items():
            V2_ENGINE_CONFIG[k]=v
    print(json.dumps({"seed":args.seed,"games_per_arm":args.games,"arms":output},indent=2))

if __name__=="__main__":
    main()
