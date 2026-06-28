# [edge-prosecutor 2026-06-16] Part 2: multiple-testing, cost, regime tail, effective-N, purge, held-out.
import os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'confluence'))
import engine as E
import indicators as IND

COMBO=['c>sma200','z<-2']
data=E.load_all()
rng=np.random.default_rng(7)

def pool(tp=0.5,sl=2.0,H=10,cost=2e-4):
    nets,wins,dates,tks=[],[],[],[]
    for tk in E.TICKERS:
        df,ind=data[tk]
        # recompute net at custom cost
        o=df['Open'].values;h=df['High'].values;l=df['Low'].values;c=df['Close'].values
        atr=IND.atr(df,14).values;n=len(df);net=np.full(n,np.nan)
        for t in range(n):
            if t+1>=n or np.isnan(atr[t]):continue
            last=min(t+H,n-1)
            if t+1>last:continue
            entry=o[t+1];tgt=entry+tp*atr[t];stp=entry-sl*atr[t];ex=None
            for j in range(t+1,last+1):
                if o[j]<=stp:ex=o[j];break
                if l[j]<=stp and h[j]>=tgt:ex=stp;break
                if l[j]<=stp:ex=stp;break
                if o[j]>=tgt:ex=o[j];break
                if h[j]>=tgt:ex=tgt;break
            if ex is None:ex=c[last]
            net[t]=(ex-entry)/entry-cost
        win=net>0
        P=E.build_predicates(ind,df);m=np.ones(n,bool)
        for cc in COMBO:m&=np.asarray(P[cc]).astype(bool)
        v=(~np.isnan(net))&m;dt=pd.to_datetime(df.index)
        nets.append(net[v]);wins.append((net[v]>0).astype(float));dates.append(dt[v]);tks.append(np.array([tk]*v.sum()))
    return np.concatenate(nets),np.concatenate(wins),np.concatenate([d.values for d in dates]),np.concatenate(tks)

# ============ ATTACK 7: COST / EXECUTION REALISM (gap-down buys) ============
print("="*78); print("ATTACK 7: COST STRESS (you BUY weakness -> gap-down entry slippage)"); print("="*78)
for cost in [2e-4,5e-4,1e-3,2e-3]:
    net,win,dt,tk=pool(cost=cost)
    print(f"  cost={cost*1e4:.0f}bp: n={len(net)} win={win.mean():.1%} exp={net.mean()*100:+.3f}% "
          f"PF={net[net>0].sum()/-net[net<=0].sum():.2f}")
# breakeven cost
net0,win0,_,_=pool(cost=0.0)
be_cost=net0.mean()
print(f"  gross exp (0 cost)={be_cost*100:+.3f}% -> breakeven round-trip cost ~ {be_cost*1e4:.1f}bp")

# ============ ATTACK 5: REGIME FRAGILITY — worst windows, tail, streaks ============
print("\n"+"="*78); print("ATTACK 5: REGIME FRAGILITY (asymmetric -2ATR stop tail)"); print("="*78)
net,win,dt,tk=pool(cost=2e-4); dtp=pd.to_datetime(dt)
print(f"  worst single trade: {net.min()*100:+.2f}%   best: {net.max()*100:+.2f}%")
print(f"  avg_win={net[net>0].mean()*100:+.2f}%  avg_loss={net[net<=0].mean()*100:+.2f}%  "
      f"win/loss size ratio={abs(net[net>0].mean()/net[net<=0].mean()):.2f}")
# stress windows
for lab,a,b in [('2020 Covid','2020-02-01','2020-05-01'),('2022 bear','2022-01-01','2022-12-31'),
                ('Aug2015','2015-08-01','2015-10-01'),('Dec2018','2018-10-01','2019-01-15'),
                ('2025','2025-01-01','2025-12-31')]:
    m=(dtp>=pd.Timestamp(a))&(dtp<=pd.Timestamp(b))
    if m.sum():
        print(f"  {lab:12s} n={m.sum():3d} win={win[m].mean():.0%} exp={net[m].mean()*100:+.2f}% "
              f"worst={net[m].min()*100:+.2f}%")
    else:
        print(f"  {lab:12s} n=0 (no signals)")
# worst consecutive-loss streak per ticker (time-ordered)
print("  worst loss streak & rolling DD per ticker:")
for t in E.TICKERS:
    mm=tk==t; o=np.argsort(dtp[mm].values); n_t=net[mm][o]
    streak=mx=0
    for x in n_t:
        if x<=0: streak+=1; mx=max(mx,streak)
        else: streak=0
    eq=np.cumprod(1+n_t);peak=np.maximum.accumulate(eq);dd=((eq-peak)/peak).min()
    print(f"    {t}: worst_consec_losses={mx} worst_dd={dd*100:.1f}% worst_trade={n_t.min()*100:+.2f}%")

# STACKED crash: if SPY+QQQ+IWM all stop same week, positions stack -> 3x DD
print("\n  STACKED same-day cofire (3 positions open at once):")
day=pd.to_datetime(dt); ud=pd.Series(net).groupby(day).agg(['size','sum','min'])
multi=ud[ud['size']>=2]
print(f"    days with >=2 simultaneous positions: {len(multi)}/{ud.shape[0]} ({len(multi)/ud.shape[0]:.0%})")
print(f"    worst same-day SUM of nets (stacked loss): {ud['sum'].min()*100:+.2f}% on {ud['sum'].idxmin().date()}")
triple=ud[ud['size']==3]
if len(triple):
    print(f"    days all 3 fire: {len(triple)}  worst triple-day sum: {triple['sum'].min()*100:+.2f}%")

# ============ ATTACK 6: CROSS-TICKER ERROR CORRELATION / EFFECTIVE N ============
print("\n"+"="*78); print("ATTACK 6: CROSS-TICKER ERROR CORRELATION & EFFECTIVE N"); print("="*78)
# build per-day win indicator matrix for the 3 tickers on days where >1 fired
dser={t:pd.Series((net[tk==t]>0).astype(int), index=pd.to_datetime(dt[tk==t])) for t in E.TICKERS}
W=pd.DataFrame(dser)
# pairwise corr of WIN outcomes on co-fire days
print("  pairwise correlation of trade OUTCOME (win=1/loss=0) on co-fire days:")
co=W.dropna(how='all')
for a in range(3):
    for b in range(a+1,3):
        ta,tb=E.TICKERS[a],E.TICKERS[b]
        both=W[[ta,tb]].dropna()
        if len(both)>10:
            r=both[ta].corr(both[tb])
            print(f"    {ta}-{tb}: co-fire days={len(both)}  outcome corr={r:+.2f}")
# effective N via avg pairwise outcome correlation among co-firing trades
# crude: N_eff = N / (1 + (m-1)*rho) using cluster sizes per day
sizes=pd.Series(net).groupby(pd.to_datetime(dt)).size()
# avg outcome corr
rs=[]
for a in range(3):
    for b in range(a+1,3):
        both=W[[E.TICKERS[a],E.TICKERS[b]]].dropna()
        if len(both)>10: rs.append(both[E.TICKERS[a]].corr(both[E.TICKERS[b]]))
rho=np.nanmean(rs)
avg_clust=sizes.mean()
N=len(net); Neff=N/(1+(avg_clust-1)*max(rho,0))
print(f"  avg pairwise outcome corr rho={rho:+.3f}  avg cluster/day={avg_clust:.2f}")
print(f"  N={N} -> effective N ~= {Neff:.0f}  (design-effect inflation of CIs by ~{np.sqrt(N/Neff):.2f}x)")

# ============ ATTACK 3b: HELD-OUT 2026 n=15 power ============
print("\n"+"="*78); print("ATTACK 3b: HELD-OUT 2026 n=15 — is 100% anything but noise?"); print("="*78)
m26=(dtp>=pd.Timestamp('2026-01-01'))&(dtp<=pd.Timestamp('2026-06-10'))
print(f"  2026: n={m26.sum()} win={win[m26].mean():.0%} exp={net[m26].mean()*100:+.3f}%")
# if true win rate were the null 79.8%, P(15/15 wins) =
from scipy.stats import binomtest
p_null=0.798; n15=int(m26.sum()); k=int(win[m26].sum())
print(f"  under null base 79.8%: P({k}/{n15} wins) = {p_null**n15:.4f}  (i.e. {n15}/{n15} is {1/p_null**n15:.0f}:1)")
print(f"  but a {n15}-trade window CANNOT distinguish 80% from 88%: 95% CI on 15/15 = "
      f"[{binomtest(k,n15).proportion_ci()[0]:.1%},100%]")
# how many trades needed to distinguish 80 vs 88 at 80% power?
from scipy.stats import norm
p1,p2=0.798,0.883; pbar=(p1+p2)/2
z_a=norm.ppf(0.975); z_b=norm.ppf(0.80)
n_need=((z_a*np.sqrt(2*pbar*(1-pbar))+z_b*np.sqrt(p1*(1-p1)+p2*(1-p2)))/(p2-p1))**2
print(f"  n needed to distinguish 80% vs 88% at 80% power (2-sided 0.05): ~{n_need:.0f} trades")
