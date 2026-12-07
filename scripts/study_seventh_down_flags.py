"""Exploratory seventh-down flag model, not the Viperball game engine.

Requires NumPy. Run with Python 3 from any directory.
Each variant shares the same 30,000 synthetic matchups and random draws.
The freeze option stops the game clock for flag snaps, but not for the
ordinary continuation after a first down. See the dated research report
for assumptions, limitations, and the proposed regulation-only rules.
"""
import numpy as np
N=30000
rng=np.random.default_rng(20261206)
U=rng.random((2,24,N,16)); strength=rng.normal(0,.055,N); coach=rng.uniform(-.12,.12,(N,2)); ot=rng.random(N); ix=np.arange(N)
def prob(y):return np.select([y<=1,y<=3,y<=7,y<=12,y<=19],[.45,.35,.32,.26,.18],default=.10)
def sim(mode,adapt=False,reserve=True,freeze=False):
 s=np.zeros((N,2)); f=np.zeros((N,2),int); q4=np.full(N,np.nan); unt_side=np.full(N,-1); C={k:np.zeros(N) for k in 'drives failed6 flag7 flag8 conv7 conv8 extra_snaps seconds flag_seconds flag_pts untimed7 untimed8 untimed_scores untimed8_scores untimed8_win untimed_win untimed_tie late_flags late_lead late_trail late_red unused q4win reg_tie flag_kick eighth_eligible sixth_adapt rescued finalmargin points'.split()}
 for half in range(2):
  if mode:f[:]=1 if mode==1 or half==0 else f+1
  t=np.full(N,1200.); start=np.full(N,20.); side0=(ix+half)%2
  for d in range(24):
   z=U[half,d]; side=(side0+d)%2; other=1-side; diff=s[ix,side]-s[ix,other]; active=t>0
   if half==1:q4=np.where((t<=600)&np.isnan(q4),s[:,0]-s[:,1],q4)
   length=52+125*z[:,0]; t0=t.copy(); t=np.maximum(0,t-length); active &= length<=t0+15
   if not active.any():break
   C['drives']+=active
   td=np.clip(.22+np.where(side==0,strength,-strength)+.0019*(start-20),.075,.48); sk=.105; fg=.097; fail=.066
   add=.025*(adapt & (f[ix,side]>0)&((abs(diff)<=12)|((half==1)&(t<300))))
   x=z[:,1]; pts=np.where(x<td,9,np.where(x<td+sk,5,np.where(x<td+sk+fg,3,0)))*active
   failed=active&(x>=td+sk+fg)&(x<td+sk+fg+fail+add); C['failed6']+=failed; C['sixth_adapt']+=failed&(x>=td+sk+fg+fail)
   field=np.clip((start+10+48*z[:,2]).astype(int),5,98); ytg=np.minimum(np.minimum(20,(1+20*z[:,3]**1.1).astype(int)),100-field)
   eligible=failed.copy(); used=np.zeros(N,bool); at0=np.zeros(N,bool)
   for flagno in (7,8):
    if mode==0 or (flagno==8 and mode!=2):break
    eligible &= f[ix,side]>0
    if flagno==8:C['eighth_eligible']+=eligible
    late=(half==1)&(t<=300); expired=t<=0; needed=-diff; close=abs(diff)<=9; red=field>=80; short=ytg<=3
    if flagno==8:use=late&(field>=65)&close&((diff<=0)|short)&(red|short|(t<=90))
    else:
     val=prob(ytg)*(2+field*.045)+.5*red+1*(late&close)+.45*(late&(diff>0)&close)
     threshold=(1.5 if mode==1 or not reserve else 1.8)+coach[ix,side]+.65*(abs(diff)>22)-.65*((t<=180)&((half==1)|(mode==1)))
     use=(val>=threshold)&((field>=35)|short)&((abs(diff)<=28)|red)
    use=np.where(expired,(half==1)&(diff<=0)&(needed<=9)&(field>=65),use)&eligible
    f[ix,side]-=use; used|=use; at0|=use&expired; C['flag'+str(flagno)]+=use; C['extra_snaps']+=use
    C['late_flags']+=use&late; C['late_lead']+=use&late&(diff>0); C['late_trail']+=use&late&(diff<0); C['late_red']+=use&late&red; C['untimed'+str(flagno)]+=use&expired
    k=5+(flagno-7)*4; v=z[:,k]; w=z[:,k+1]; w2=z[:,k+2]; dt=np.minimum(t,12+18*z[:,k-1])*use*(not freeze); t-=dt; C['seconds']+=dt; C['flag_seconds']+=dt
    kick=use&(field>=65)&(expired|(t<=35))&(needed>=0)&(needed<=5)&~((needed==0)&~late); C['flag_kick']+=kick
    kp=np.where(needed>=3,5,3); hit=np.clip(np.where(kp==5,.64,.69)+.008*(field-70),.35,.95); pts=np.where(kick&(v<hit),kp,pts)
    conv=use&~kick&(v<prob(ytg)); C['conv'+str(flagno)]+=conv; C['rescued']+=conv
    tdnow=np.clip((field-55)/85,.025,.9); direct=conv&(w<tdnow); pts=np.where(direct,9,pts)
    cont=conv&~direct&(t>0); dt2=np.minimum(t,35+65*w2)*cont; t-=dt2; C['seconds']+=dt2; C['extra_snaps']+=np.where(cont,np.maximum(1,np.round(dt2/17)),0)
    pts=np.where(cont&(w2<.27+field*.003),9,np.where(cont&(w2<.78),np.where(z[:,13]<.45,5,3),pts))
    if flagno==8:C['untimed8_scores']+=use&expired&(pts>0)
    eligible=use&~kick&~conv&(w>=.065); gain=(w2*ytg).astype(int); field=np.minimum(99,field+gain);ytg=np.maximum(1,ytg-gain)
   C['flag_pts']+=pts*used; C['untimed_scores']+=(pts>0)&at0; unt_side=np.where((pts>0)&at0,side,unt_side)
   s[ix,side]+=pts; start=np.where(pts>0,np.clip(20+s[ix,side]-s[ix,other],1,80),20+25*z[:,15]);
  if half==1:q4=np.where(np.isnan(q4),s[:,0]-s[:,1],q4)
 diff=s[:,0]-s[:,1]; win=np.where((diff>0)|((diff==0)&(ot<.5)),1,-1); C['unused']=4-C['flag7']-C['flag8'] if mode else f.sum(1); C['reg_tie']=diff==0; C['untimed_tie']=(unt_side>=0)&(diff==0); C['untimed_win']=((unt_side==0)&(diff>0))|((unt_side==1)&(diff<0)); C['untimed8_win']=(C['untimed8_scores']>0)&(C['untimed_win']>0); C['q4win']=q4*win<0; C['finalmargin']=abs(diff); C['points']=s.sum(1); C['close']=abs(diff)<=9; C['winner']=win; return C
if __name__=='__main__':
 base=sim(0)
 for mode,adapt,reserve in [(0,False,True),(1,False,True),(2,False,True),(1,True,True),(2,True,True),(2,False,False)]:
  c=base if not mode else sim(mode,adapt,reserve); print(mode,adapt,reserve,{k:round(v.mean(),5) for k,v in c.items() if k!='winner'},'changed',round((c['winner']!=base['winner']).mean(),5),'stack_games',round((c['flag8']>0).mean(),5),'flag_games',round((c['flag7']>0).mean(),5),flush=True)
 for mode in (1,2):
  c=sim(mode,True,True,freeze=True); print('freeze',mode,{k:round(v.mean(),5) for k,v in c.items() if k!='winner'},'stack_games',round((c['flag8']>0).mean(),5),'flag_games',round((c['flag7']>0).mean(),5),flush=True)
