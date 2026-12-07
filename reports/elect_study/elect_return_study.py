#!/usr/bin/env python3
"""Exploratory Viperball elected-return study (not a full game-engine run).

Roster-derived summaries: 14 stored CVL team JSON files, current rating scale;
punter profiles calculated with the engine's punter_profile formula, using the
best eligible static-roster punter; return ratings are weighted averages of
eligible static-roster returners. No generated lineup/depth, live fatigue, or
coach-specific tactics. Punt distance, bounce, return, and scoring formulas
follow engine/punting.py and the corresponding game_engine.py punt paths.

Test free punts (no snap, rush, fake or block) from selected launch lines.
An untouched kick out of bounds yields the receiving side its original Delta
spot plus 12 yards. Deliberate OOB is assumed feasible; accidental OOB is a
sensitivity parameter (no such probability is calibrated for this new restart).
A live ball in the end zone can still produce a pindown. A recovered muff is
modeled as a 5–15 yard LOSS from the catch spot, unlike the existing ordinary
punt implementation's sign. Sensitivity to that interpretation is exposed.

Restart value = expected offensive points from the resulting drive, or 6 for
a Discount, or -0.5 minus opponent drive value for a muff lost to kicker, or
receiving drive value at the 25 minus 1 for a pindown. This is a local proxy,
not full-game win probability. The kicking side minimizes the receiver's
expected restart value across legal kick types and deliberate OOB; the receiver
can take Delta or elect. Both decide from distributions, not realized draws.

Reproduce with Python 3 + NumPy: python elect_return_study.py
"""
from pathlib import Path
import csv
import json
import numpy as np

# Team, punt distance rating, placement rating, style, return speed, agility,
# weighted archetype return modifier, muff modifier, TD speed bonus, team speed.
TEAMS = [
    ('Hawaii',56,54,'continental',40.359,39.875,1,1.019,1,28),
    ('Gonzaga',86,99,'aussie',55.218,61.035,1,1.035,1.091,25),
    ('Portland',57,45,'aussie',43.704,46.325,1.016,1,1.032,37),
    ('Michigan',65,67,'aussie',42.502,42.017,1.032,1.003,1.049,44),
    ('Oregon',63,59,'continental',56.03,53.057,1.018,.972,1.115,44),
    ('Washington',78,74,'continental',57.222,49.273,1,1.012,1.094,41),
    ('Stanford',99,99,'aussie',46.339,47.031,1,1.058,1.061,41),
    ('Duke',99,99,'continental',40.003,41.446,.994,.976,1,32),
    ('Alabama',42,47,'aussie',42.717,45.155,1.049,1.105,1.046,49),
    ('Notre Dame',57,77,'aussie',37.288,39.427,.995,.975,1.022,42),
    ('Army',88,99,'aussie',45.078,42.966,1.017,1.011,1.02,30),
    ('Navy',69,64,'aussie',43.13,46.497,1.018,1.019,1.021,31),
    ('Fresno State',98,79,'continental',56.498,55.998,1.022,1,1.092,34),
    ('San Diego State',67,57,'continental',35.905,39.963,1.02,1,1.013,37),
]
DRIVE = np.array([2.21,2.47,2.72,2.76,2.96,3.06,3.15,3.23,3.33,3.45,3.90,4.23,4.74,4.57,4.63,5.03,5.10,6.89,7.21,7.93])
YARDS = np.arange(0,100,5)
N = 10000
SEED=20261207
LAUNCHES=[20,25,30,35,40,45,50]
DELTAS=[10,12,15,18,20,22,25,30,35,40,45,50,60,70,80]
ACTIONS=['spiral','drop','rugby']


def ep(y):
    return np.interp(y,YARDS,DRIVE)

def old(x):
    return 70+(x-35)*.5

def kick_scale(x):
    return np.clip(60+(x-15)*.5,40,100)


def draw_live(kicker, receiver, launch, kind, draws, *, weather=1., return_mod=1.1,
              return_td_mod=1.1, returner_muff=.95, coverage=1.1, muff_bonus=1.1,
              recovered_muff_sign=-1):
    """One shared set of draws across punt strategies; return outcomes as arrays."""
    _, d,p,style,*_=kicker
    _,_,_,_,speed,agility,arch,muff,td_speed,avg=receiver
    to_goal=100-launch
    ds=(kick_scale(d)-85)/10
    ps=(kick_scale(p)-85)/10
    # Matches PUNT.sample_punt except explicit shared draws for comparison.
    if kind=='spiral':
        dist=(to_goal+4+(7-2*ps)*draws['z_dist'] if launch>=50 else 60+8*ds+9*draws['z_dist'])*weather
    elif kind=='drop':
        dist=np.minimum(to_goal-7+max(2.5,7-3*ps)*draws['z_dist'],46+6*ds)
        stops=(dist>=to_goal)&(draws['u_stop']<.45+.35*max(0,ps))
        dist=np.where(stops,to_goal-(1+3*draws['u_stop_distance']),dist)*max(.85,weather)
    else:
        dist=(38+5*ds+6*draws['z_dist']+24*draws['u_roll'])*max(.9,weather)
    dist=np.maximum(8,np.rint(dist)).astype(int)
    if kind=='spiral':
        bounce=np.array([-15,-10,10,15,20,25])[draws['bounce_idx']]
        dist=np.where(draws['u_bounce']<.07,np.clip(dist+bounce,10,80),dist)
    # No regular snap/rush/suppression on a free restart punt.
    landing=launch+dist
    in_end=landing>=100
    land_spot=np.maximum(1,100-np.minimum(99,landing))
    # Existing normal punt handles muffs, TD and a late end-zone bounce in this order.
    mp=.05*muff_bonus*returner_muff*muff*{'spiral':1.,'drop':.85,'rugby':1.6}[kind]
    muffed=(~in_end)&(draws['u_muff']<mp)
    lost=muffed&(draws['u_recover']>=.55)
    recovered=muffed&~lost
    td=(~in_end)&~muffed&(draws['u_td']<.03*td_speed*arch*return_td_mod/coverage)
    late_bounce=(~in_end)&~muffed&~td&(landing>=93)&(draws['u_endbounce']<.35+.08*(landing-93))
    end=in_end|late_bounce
    escape=np.clip(old(avg)/90/coverage**.25,.75,.98)
    pindown=end&(draws['u_escape']>=escape)
    endreturn=end&~pindown
    # Field-width multiplier: normal punt from centre, default 53 1/3 yard width.
    squeeze=160/6-np.abs(draws['u_width']*28-14)
    width_mod=np.clip((squeeze-16)/(160/6)*.3-max(0,coverage-1)*.1,-.35,.15)
    ret_base=np.maximum(0,np.trunc(12+8*draws['z_return']))
    ret=np.maximum(0,np.trunc(ret_base*((.6*old(speed)+.4*old(agility))/80)*arch*return_mod/coverage*(1+width_mod)*{'spiral':1.,'drop':.45,'rugby':.4}[kind])).astype(int)
    ret=np.where(land_spot>5,ret,0)
    spots=np.clip(land_spot+ret,1,99)
    spots=np.where(recovered,np.clip(land_spot+recovered_muff_sign*draws['muff_loss'],1,99),spots)
    spots=np.where(endreturn,draws['end_spot'],spots)
    spots=np.where(pindown,25,spots)
    opp_spot=np.clip(landing+draws['recover_yards'],1,99)
    value=ep(spots)-pindown.astype(float)
    value=np.where(td,6.,value)
    value=np.where(lost,-.5-ep(opp_spot),value)
    drive=~td&~lost
    return dict(value=value,spot=spots,drive=drive,td=td,lost=lost,pin=pindown,muff=muffed,dist=dist)


def random_draws(rng,n):
    draws={k:rng.random(n) for k in ['u_stop','u_stop_distance','u_roll','u_bounce','u_muff','u_recover','u_td','u_endbounce','u_escape','u_width','u_oob']}
    draws.update(z_dist=rng.normal(size=n),z_return=rng.normal(size=n),bounce_idx=rng.integers(0,6,n),muff_loss=rng.integers(5,16,n),end_spot=rng.integers(15,26,n),recover_yards=rng.integers(0,6,n))
    return draws


def choose_summary(live, delta, oobpen, accident, u_oob):
    """Pick kicker's action by expected restart value; retain event distribution."""
    ospot=min(99,delta+oobpen)
    oval=float(ep(ospot))
    choices=[]
    for kind,r in live.items():
        # OOB is an untouched kick, before fielding or any live result.
        oob=u_oob<accident
        v=np.where(oob,oval,r['value'])
        sp=np.where(oob,ospot,r['spot'])
        drv=np.where(oob,True,r['drive'])
        td=r['td']&~oob; lost=r['lost']&~oob; pin=r['pin']&~oob
        better=drv&(sp>delta); worse=drv&(sp<delta)
        choices.append((float(v.mean()),kind,float(sp[drv].mean()),float(td.mean()),float(lost.mean()),float(pin.mean()),float(better.mean()),float(worse.mean()),float(oob.mean()),float(np.mean((v>ep(delta))))))
    # Cost of intentionally denying the live return.
    choices.append((oval,'oob',float(ospot),0.,0.,0.,float(ospot>delta),float(ospot<delta),1.,float(oval>ep(delta))))
    return min(choices,key=lambda c:(c[0],c[1]))


def experiment(n=N):
    # Normal coverage and normal return personnel; alternatives explicitly
    # modify only the existing ST scheme factors.
    scenarios={
        'base':{},
        'elite_return':dict(return_mod=1.4,return_td_mod=1.6,returner_muff=1.1),
        'tight_coverage':dict(coverage=1.35,muff_bonus=1.3),
        'shorter_kick':dict(weather=.9),
        'longer_kick':dict(weather=1.1),
        'muff_engine_sign':dict(recovered_muff_sign=1),
    }
    rows=[]; pairing=[]
    for launch in LAUNCHES:
        for scen,kwargs in scenarios.items():
            if scen!='base' and launch!=35: continue
            keys=[]
            for i,k in enumerate(TEAMS):
                for j,r in enumerate(TEAMS):
                    if i==j: continue
                    rng=np.random.default_rng(np.random.SeedSequence([SEED,i,j,launch]))
                    draws=random_draws(rng,n)
                    legal=['spiral'] if k[3]=='continental' else ACTIONS
                    live={kind:draw_live(k,r,launch,kind,draws,**kwargs) for kind in legal}
                    for pen,acc in [(12,.05),(12,0.),(12,.15),(0,.05)]:
                        if scen!='base' and (pen!=12 or acc!=.05):continue
                        if launch!=35 and (pen!=12 or acc!=.05):continue
                        for delta in DELTAS:
                            v,action,spot,td,lost,pin,better,worse,oob,pbetter=choose_summary(live,delta,pen,acc,draws['u_oob'])
                            gain=v-float(ep(delta))
                            pairing.append((launch,scen,pen,acc,delta,k[0],r[0],gain,action,spot,td,lost,pin,better,worse,oob,pbetter))
    # Summarize equal-weight pairings, no claims about actual league matchup frequencies.
    from collections import defaultdict,Counter
    groups=defaultdict(list)
    for p in pairing: groups[p[:5]].append(p[5:])
    for key,grp in sorted(groups.items()):
        a=np.array([p[2] for p in grp]); chosen=[p for p in grp if p[2]>0.05]; forced=[p for p in grp if p[2]>0]
        def mean_at(seq,idx):return float(np.mean([p[idx] for p in seq])) if seq else 0.
        row=dict(zip(['launch','scenario','oob_penalty','accidental_oob','delta'],key))
        row.update(pairings=len(grp),election_rate=float(np.mean(a>.05)),positive_rate=float(np.mean(a>0)),mean_gain_if_elect=mean_at(chosen,2),mean_gain_all=float(a.mean()),mean_gain_option=float(np.maximum(a,0).mean()),kick_oob_share=mean_at([(p[0],p[1],p[2],int(p[3]=='oob')) for p in chosen],3),mean_start=mean_at(chosen,4),td_rate=mean_at(chosen,5),muff_lost_rate=mean_at(chosen,6),pin_rate=mean_at(chosen,7),better_spot=mean_at(chosen,8),worse_spot=mean_at(chosen,9),total_oob=mean_at(chosen,10),value_beats_delta=mean_at(chosen,11),worst_gain=float(a.min()),best_gain=float(a.max()),median_gain=float(np.median(a)))
        rows.append(row)
    out=Path(__file__).resolve().parent
    with (out/'elect_restart_summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    with (out/'elect_restart_pairings.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['launch','scenario','oob_penalty','accidental_oob','delta','kicker','receiver','expected_gain','kick_action','mean_start_if_possession','discount_rate','muff_lost_rate','pindown_rate','better_spot','worse_spot','oob_rate','value_beats_delta']);w.writerows(pairing)
    print('base 35, OOB 12, 5% accidental (rates percent)')
    for r in rows:
        if (r['launch'],r['scenario'],r['oob_penalty'],r['accidental_oob'])==(35,'base',12,.05):
            print('delta %2d elect %5.1f gain %+.3f start %5.1f intentional oob %5.1f all oob %5.1f TD %4.1f mufflost %4.1f pin %4.1f worse %5.1f' %(r['delta'],100*r['election_rate'],r['mean_gain_if_elect'],r['mean_start'],100*r['kick_oob_share'],100*r['total_oob'],100*r['td_rate'],100*r['muff_lost_rate'],100*r['pin_rate'],100*r['worse_spot']))
    print('\nLaunch-line sensitivity, delta=10/20/30')
    for launch in LAUNCHES:
        rr=[r for r in rows if (r['launch'],r['scenario'],r['oob_penalty'],r['accidental_oob'])==(launch,'base',12,.05) and r['delta'] in [10,20,30]]
        print(launch,[(r['delta'],round(100*r['election_rate'],1),round(r['mean_gain_option'],3),round(100*r['kick_oob_share'],1)) for r in rr])
    print('\n35 line sensitivities, delta 10/20/30')
    for r in rows:
        if r['launch']==35 and r['delta'] in (10,20,30):
            print(r['scenario'],r['oob_penalty'],r['accidental_oob'],r['delta'],round(100*r['election_rate'],1),round(r['mean_gain_option'],3),round(100*r['kick_oob_share'],1))
    print('Pairing/condition rows',len(pairing),'summary rows',len(rows))
    return rows

if __name__=='__main__':experiment()
