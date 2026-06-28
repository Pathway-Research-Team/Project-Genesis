# [edge-prosecutor 2026-06-16] supplemental: B&H NET of same 5bp cost vs bracket, + 80%-shares-breakeven check.
import os, sys, glob
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(HERE,'confluence'))
import indicators as IND
exec(open(os.path.join(HERE,'adjudicate_intraday_oversold_20260616.py')).read().split('print("="*100)')[0])  # reuse loaders/consts
# rebuild minimal
COST_LIVE=5e-4; COST_BT=2e-4; H=12; RNG=np.random.default_rng(7)
def to_h(tk):
    h=to_hourly_rth(load_minute(tk)); ind=IND.compute(h); return h,ind
def lf(df,cost):
    o=df['Open'].values;hh=df['High'].values;l=df['Low'].values;c=df['Close'].values;atr=IND.atr(df,14).values;n=len(df)
    net=np.full(n,np.nan);ex=np.full(n,-1,int)
    for t in range(n):
        if t+1>=n or np.isnan(atr[t]):continue
        last=min(t+H,n-1)
        if t+1>last:continue
        e=o[t+1];tg=e+0.5*atr[t];st=e-2.0*atr[t];xp=None;ej=last
        for j in range(t+1,last+1):
            if o[j]<=st:xp=o[j];ej=j;break
            if l[j]<=st and hh[j]>=tg:xp=st;ej=j;break
            if l[j]<=st:xp=st;ej=j;break
            if o[j]>=tg:xp=o[j];ej=j;break
            if hh[j]>=tg:xp=tg;ej=j;break
        if xp is None:xp=c[last];ej=last
        net[t]=(xp-e)/e-cost;ex[t]=ej
    return net,ex
print("[SUPP] B&H net of SAME 5bp cost vs bracket net5; and 'win-rate vs shares-EV' framing")
for tk in ['SPY','QQQ','IWM','POOLED']:
    tks=['SPY','QQQ','IWM'] if tk=='POOLED' else [tk]
    brk=[];bhk=[]
    for t2 in tks:
        h,ind=to_h(t2);net5=lf(h,COST_LIVE)[0]-(COST_BT-COST_BT);net5=lf(h,COST_BT)[0]-(COST_LIVE-COST_BT)
        ex=lf(h,COST_BT)[1];valid=~np.isnan(lf(h,COST_BT)[0])
        sig=(ind['rsi14'].values<30)&(ind['adx'].values>25)&valid
        o=h['Open'].values;c=h['Close'].values;n=len(h)
        idx=np.where(sig)[0]
        for t in idx:
            if t+1>=n:continue
            last=min(t+H,n-1)
            if t+1>last:continue
            bh_gross=(c[last]-o[t+1])/o[t+1]
            brk.append(net5[t]);bhk.append(bh_gross-COST_LIVE)  # B&H net of 5bp too
    brk=np.array(brk);bhk=np.array(bhk)
    print(f"  {tk:7s} n={len(brk):4d}  bracket_net5: win={np.mean(brk>0):.1%} mean={brk.mean()*100:+.3f}%  | "
          f"B&H_net5: win={np.mean(bhk>0):.1%} mean={bhk.mean()*100:+.3f}%  | diff(mean)={(brk.mean()-bhk.mean())*100:+.4f}%")
