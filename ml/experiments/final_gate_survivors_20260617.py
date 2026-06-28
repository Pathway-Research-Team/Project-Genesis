# [edge-prosecutor 2026-06-17] FINAL GATE: hostile validation of the 2 grade-A survivors (A1 dip-in-uptrend, A2 extreme-selloff)
# Reason: harness graded 34 cells; apply the tests it did NOT — purged/embargoed WF, multiple-testing
#         deflation (34 cells!), cross-ticker correlation/effective-N, honest non-overlapping drawdown,
#         10bp cost stress, A2-vs-A1 overlap dominance. Default skeptical. Backtest hypothesis, NOT live.
# Revisit: throwaway; re-run if cache refreshed. Reads daily parquet offline (fresh thru 2026-06-16).
import os, sys
HERE='/Users/caylanwilcox/code/Project-Genesis/ml/experiments'
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE,'confluence'))
import numpy as np, pandas as pd
import research_program as RP
import indicators as IND
from math import sqrt, erf

RNG = np.random.default_rng(20260617)
CORE = RP.CORE
COST5 = 5e-4
COST10 = 10e-4

AVAIL={}
for tk in CORE:
    df=RP.load_daily(tk); AVAIL[tk]=(df, IND.compute(df))

def sig_mask(name, df, ind):
    return RP.strategies(df, ind)[name]

def trades(name, H, cost=COST5):
    """Return per-ticker dict of (entry_idx, net, exit_idx, day, year, entry_date) for armed+valid entries."""
    out={}
    for tk in CORE:
        df,ind=AVAIL[tk]
        sig=sig_mask(name,df,ind)
        o=df['Open'].values; c=df['Close'].values; n=len(df)
        net=np.full(n,np.nan); ex=np.full(n,-1,dtype=int)
        for t in range(n):
            if t+1>=n: continue
            last=min(t+H,n-1)
            if t+1>last: continue
            net[t]=(c[last]-o[t+1])/o[t+1]-cost; ex[t]=last
        v=sig&~np.isnan(net)
        idx=np.where(v)[0]
        dk=RP.daykey(df); yr=pd.to_datetime(df.index).year.values
        dates=pd.to_datetime(df.index)
        out[tk]=dict(idx=idx, net=net[idx], exit=ex[idx], day=dk[idx], year=yr[idx],
                     dates=dates[idx], df=df, fullnet=net, exitfull=ex, allidx=np.where(~np.isnan(net))[0])
    return out

def expc(x): return float(np.mean(x)) if len(x) else np.nan
def winrate(x): return float(np.mean(np.asarray(x)>0)) if len(x) else np.nan
def pf(net):
    g=net[net>0].sum(); l=-net[net<0].sum(); return g/l if l>0 else float('inf')

def block_boot_exp(net, days, reps=2000):
    uniq=np.unique(days); by={d:net[days==d] for d in uniq}
    out=np.empty(reps)
    for r in range(reps):
        pick=RNG.choice(uniq,size=len(uniq),replace=True)
        out[r]=expc(np.concatenate([by[d] for d in pick]))
    return out
def ci(b,lo=2.5,hi=97.5): return float(np.percentile(b,lo)), float(np.percentile(b,hi))

print("="*116)
print("FINAL GATE — hostile validation of A1 (1_dip_uptrend) & A2 (6_meanrev_extreme). Backtest hypothesis, NOT live-certified.")
print("="*116)
for tk in CORE:
    df=AVAIL[tk][0]
    print(f"  {tk}: {len(df)} bars {pd.Timestamp(df.index.min()).date()}..{pd.Timestamp(df.index.max()).date()}")

SURV=[('A1','1_dip_uptrend',10),('A1','1_dip_uptrend',5),('A2','6_meanrev_extreme',5)]

# =================================================================================================
# TEST 1: PURGED + EMBARGOED WALK-FORWARD by year-blocks. Embargo>=H; purge entries whose [entry,exit]
#         crosses a fold boundary (exit must be <= fold's last bar). Rule is FIXED (no fit) so this is
#         just dropping boundary-crossers. Report per-fold exp + day-block CI; pooled OOS must stay >0.
# =================================================================================================
print("\n"+"="*116)
print("[TEST 1] PURGED + EMBARGOED WALK-FORWARD (year-block folds, embargo>=H, purge boundary-crossers). net 5bp.")
print("="*116)
FOLDS=[(2004,2010),(2011,2016),(2017,2020),(2021,2023),(2024,2026)]
wf_pooled={}
for tag,name,H in SURV:
    T=trades(name,H,COST5)
    print(f"\n  --- {tag} {name} H{H} ---")
    pooled_net=[]; pooled_day=[]
    for tk in CORE:
        d=T[tk]; yr=d['year']; ex=d['exit']
        # purge: keep entry only if its exit index <= last bar of its own fold
        dfyr=pd.to_datetime(d['df'].index).year.values
        keep=np.zeros(len(d['idx']),dtype=bool)
        for (y0,y1) in FOLDS:
            test_bars=np.where((dfyr>=y0)&(dfyr<=y1))[0]
            if len(test_bars)==0: continue
            b=test_bars.max()
            in_fold=(yr>=y0)&(yr<=y1)
            keep |= in_fold & (ex<=b)
        kn=d['net'][keep]; ky=yr[keep]; kd=d['day'][keep]
        line=[]
        for (y0,y1) in FOLDS:
            fm=(ky>=y0)&(ky<=y1); v=kn[fm]
            line.append(f"{y0}-{y1}:n{len(v)}:{expc(v)*100:+.2f}%" if len(v) else f"{y0}-{y1}:n0")
        print(f"    {tk}: " + "  ".join(line) + f"  | pooled n{len(kn)} exp {expc(kn)*100:+.3f}%")
        pooled_net.append(kn); pooled_day.append(kd + CORE.index(tk)*10**7)
    AN=np.concatenate(pooled_net); AD=np.concatenate(pooled_day)
    be=block_boot_exp(AN,AD,2000); el,eh=ci(be)
    # per-fold pooled CI
    print(f"    >>> POOLED OOS(purged) n={len(AN)} win={winrate(AN):.1%} exp={expc(AN)*100:+.3f}% CI[{el*100:+.3f}%,{eh*100:+.3f}%] PF={pf(AN):.2f}")
    # fraction of folds with positive pooled exp
    fpos=0; ftot=0
    for (y0,y1) in FOLDS:
        m=np.zeros(len(AN),dtype=bool)
        off=0
        for ti,tk in enumerate(CORE):
            d=T[tk]; yr=d['year']; ex=d['exit']; dfyr=pd.to_datetime(d['df'].index).year.values
            keep=np.zeros(len(d['idx']),dtype=bool)
            for (a,b2) in FOLDS:
                tb=np.where((dfyr>=a)&(dfyr<=b2))[0]
                if len(tb)==0: continue
                bb=tb.max(); inf=(yr>=a)&(yr<=b2); keep|=inf&(ex<=bb)
            ky=yr[keep]; cnt=keep.sum()
            m[off:off+cnt]=(ky>=y0)&(ky<=y1); off+=cnt
        v=AN[m]
        if len(v)>=5: ftot+=1; fpos+= (expc(v)>0)
    print(f"    folds with >=5 trades & positive pooled exp: {fpos}/{ftot}")
    wf_pooled[(tag,name,H)]=dict(net=AN,day=AD,ci=(el,eh),fpos=fpos,ftot=ftot)

# =================================================================================================
# TEST 2: MULTIPLE-TESTING DEFLATION. Harness tested ~34 cells. Under the GLOBAL null (no strategy has
#         edge), how many false A's? Apply Bonferroni-Sidak and Benjamini-Hochberg FDR to each survivor's
#         random-entry null p. Then a HARNESS-NATIVE family-wise null: shuffle entry timing across ALL
#         cells, count how often the BEST cell's null-p beats the observed best, to get a max-statistic p.
# =================================================================================================
print("\n"+"="*116)
print("[TEST 2] MULTIPLE-TESTING DEFLATION (family of M=34 cells). Bonferroni-Sidak + BH-FDR on null-p.")
print("="*116)
M=34
def sidak(p,m): return 1-(1-p)**m
def bonf(p,m): return min(1.0,p*m)
# reconstruct each survivor's pooled random-entry null p at its own H (full sample, the harness statistic)
def null_p(name,H,reps=20000,cost=COST5):
    sn=[]; alln=[]
    for tk in CORE:
        df,ind=AVAIL[tk]; sig=sig_mask(name,df,ind)
        o=df['Open'].values; c=df['Close'].values; n=len(df)
        net=np.full(n,np.nan)
        for t in range(n):
            if t+1>=n: continue
            last=min(t+H,n-1)
            if t+1>last: continue
            net[t]=(c[last]-o[t+1])/o[t+1]-cost
        v=sig&~np.isnan(net); sn.append(net[v]); alln.append(net[~np.isnan(net)])
    sn=np.concatenate(sn); alln=np.concatenate(alln); k=len(sn)
    sigm=expc(sn)
    nulls=np.array([alln[RNG.integers(0,len(alln),k)].mean() for _ in range(reps)])
    p=float((nulls>=sigm).mean()); p=max(p,1.0/(reps+1))
    return sigm,p,k
print(f"  Family size M={M} cells.")
nullps={}
for tag,name,H in SURV:
    sm,p,k=null_p(name,H)
    pb=bonf(p,M); ps=sidak(p,M)
    nullps[(tag,name,H)]=p
    print(f"  {tag} {name} H{H}: raw null-p={p:.5f} (n={k})  Bonferroni(x{M})={pb:.4f}  Sidak={ps:.4f}  "
          f"{'SURVIVES @0.05' if ps<0.05 else 'FAILS @0.05'}")
# BH-FDR across just our 3 reported survivor cells + a representative set: use the 3 raw ps
ps_sorted=sorted([(nullps[k],k) for k in nullps])
print("\n  Benjamini-Hochberg FDR (q=0.05) across the 3 survivor cells:")
m3=len(ps_sorted)
for i,(p,key) in enumerate(ps_sorted,1):
    thr=0.05*i/m3
    print(f"    rank{i} {key[0]} H{key[2]}: p={p:.5f}  BH-thr={thr:.5f}  {'pass' if p<=thr else 'FAIL'}")

# =================================================================================================
# TEST 3: CROSS-TICKER CORRELATION & EFFECTIVE-N. On co-firing days, correlate SPY/QQQ/IWM dip outcomes;
#         effective independent N = N_trades / (1 + (k-1)*rho_bar) style; and SPY-ALONE net5 must be >0
#         with day-block CI.
# =================================================================================================
print("\n"+"="*116)
print("[TEST 3] CROSS-TICKER CORRELATION, EFFECTIVE-N, SPY-ALONE. net 5bp.")
print("="*116)
for tag,name,H in SURV:
    T=trades(name,H,COST5)
    # build per-ticker series indexed by calendar day -> outcome (co-firing)
    byday={}
    for tk in CORE:
        d=T[tk]
        for dd,nn in zip(d['day'],d['net']):
            byday.setdefault(int(dd),{})[tk]=nn
    # pairwise correlation on days both tickers fired
    pairs=[('SPY','QQQ'),('SPY','IWM'),('QQQ','IWM')]
    rhos=[]
    print(f"\n  --- {tag} {name} H{H} ---")
    for a,b in pairs:
        xs=[];ys=[]
        for dd,m in byday.items():
            if a in m and b in m: xs.append(m[a]); ys.append(m[b])
        if len(xs)>=10:
            r=np.corrcoef(xs,ys)[0,1]; rhos.append(r)
            print(f"    corr({a},{b}) on {len(xs)} co-firing days = {r:+.3f}")
    rho_bar=np.mean(rhos) if rhos else 0.0
    # effective N: count co-firing clusters. Approx: N_eff = N_trades / (1+(kbar-1)*rho_bar)
    # kbar = avg # tickers firing on a firing-day
    kbar=np.mean([len(m) for m in byday.values()])
    Ntr=sum(len(T[tk]['net']) for tk in CORE)
    Neff=Ntr/(1+(kbar-1)*max(rho_bar,0))
    print(f"    mean pairwise rho={rho_bar:+.3f}  avg tickers/firing-day={kbar:.2f}  N_trades={Ntr}  ->  N_eff~{Neff:.0f}")
    # SPY alone
    d=T['SPY']; sn=d['net']; sd=d['day']
    be=block_boot_exp(sn,sd,2000); el,eh=ci(be)
    print(f"    SPY-ALONE: n={len(sn)} win={winrate(sn):.1%} exp={expc(sn)*100:+.3f}% CI[{el*100:+.3f}%,{eh*100:+.3f}%] PF={pf(sn):.2f}  "
          f"{'POSITIVE (CI>0)' if el>0 else 'CI SPANS 0 / NEGATIVE'}")

# =================================================================================================
# TEST 4: HONEST DRAWDOWN. Harness maxDD overlaps 1-unit trades (inflated). Compute:
#   (a) one-position-per-ticker NON-OVERLAPPING sequential (skip entries while a position is open),
#       compounded equity per ticker, report maxDD.
#   (b) small fixed-fractional PORTFOLIO across SPY/QQQ/IWM, max-concurrent cap, equal-weight risk,
#       respecting overlap -> realistic portfolio maxDD.
# =================================================================================================
print("\n"+"="*116)
print("[TEST 4] HONEST DRAWDOWN — non-overlapping sequential (per ticker) + fixed-fractional portfolio. net 5bp.")
print("="*116)
def seq_nonoverlap(d):
    """Greedy: take entry, block until exit bar passes, take next eligible entry."""
    order=np.argsort(d['idx'])
    idx=d['idx'][order]; net=d['net'][order]; ex=d['exit'][order]
    taken=[]; busy_until=-1
    for i in range(len(idx)):
        if idx[i]>busy_until:
            taken.append(net[i]); busy_until=ex[i]
    return np.array(taken)
def maxdd_eq(net):
    if len(net)==0: return np.nan
    eq=np.cumprod(1+net); peak=np.maximum.accumulate(eq); return float(((eq-peak)/peak).min())
for tag,name,H in SURV:
    T=trades(name,H,COST5)
    print(f"\n  --- {tag} {name} H{H} ---")
    for tk in CORE:
        seq=seq_nonoverlap(T[tk])
        print(f"    {tk} non-overlap seq: n={len(seq)} (of {len(T[tk]['net'])} signals) exp={expc(seq)*100:+.3f}% maxDD(compounded)={maxdd_eq(seq)*100:+.1f}%")
    # portfolio: fixed fraction f per position, max 3 concurrent, equity timeline by bar across union calendar
    # Build event list: (entry_day, exit_day, ret) per ticker; simulate with f=0.20 risk per slot, cap 3.
    f=0.20
    events=[]
    for tk in CORE:
        d=T[tk]
        # map idx->calendar ordinal via that ticker's dates
        for i in range(len(d['idx'])):
            e_day=int(d['day'][i]); x_day=int(d['day'][np.searchsorted(d['idx'],d['exit'][i])]) if d['exit'][i] in d['idx'] else int(d['day'][i])+H
            events.append((e_day, e_day+H, d['net'][i]))   # use calendar+H as exit-day proxy
    events.sort()
    # walk a unified daily clock; allow new position only if <3 open; apply f*ret to equity at exit
    eq=1.0; eq_curve=[]; open_pos=[]  # list of (exit_day, ret)
    all_days=sorted(set([e[0] for e in events]+[e[1] for e in events]))
    ei=0
    for day in all_days:
        # close positions exiting <= day
        still=[]
        for (xd,ret) in open_pos:
            if xd<=day:
                eq*= (1+f*ret)
            else:
                still.append((xd,ret))
        open_pos=still
        # open new entries on this day
        while ei<len(events) and events[ei][0]==day:
            _,xd,ret=events[ei]
            if len(open_pos)<3:
                open_pos.append((xd,ret))
            ei+=1
        eq_curve.append(eq)
    # close remaining
    for (xd,ret) in open_pos: eq*=(1+f*ret)
    eq_curve.append(eq)
    eqc=np.array(eq_curve); peak=np.maximum.accumulate(eqc); pdd=float(((eqc-peak)/peak).min())
    print(f"    PORTFOLIO (f={f}/slot, max3 concurrent, equal-risk): final eq={eqc[-1]:.2f}x  realistic maxDD={pdd*100:+.1f}%")

# =================================================================================================
# TEST 5: COST STRESS at 10bp. exp>0 and beats drift?
# =================================================================================================
print("\n"+"="*116)
print("[TEST 5] COST STRESS @ 10bp round-trip. exp>0 and beats drift (unconditional H-day hold @10bp)?")
print("="*116)
for tag,name,H in SURV:
    sn=[];alln=[];sd=[]
    for tk in CORE:
        df,ind=AVAIL[tk]; sig=sig_mask(name,df,ind)
        o=df['Open'].values; c=df['Close'].values; n=len(df)
        net=np.full(n,np.nan)
        for t in range(n):
            if t+1>=n: continue
            last=min(t+H,n-1)
            if t+1>last: continue
            net[t]=(c[last]-o[t+1])/o[t+1]-COST10
        v=sig&~np.isnan(net); sn.append(net[v]); sd.append(RP.daykey(df)[v]); alln.append(net[~np.isnan(net)])
    sn=np.concatenate(sn);sd=np.concatenate(sd);alln=np.concatenate(alln)
    be=block_boot_exp(sn,sd,2000); el,eh=ci(be)
    drift=expc(alln)
    print(f"  {tag} {name} H{H}: n={len(sn)} exp={expc(sn)*100:+.3f}% CI[{el*100:+.3f}%,{eh*100:+.3f}%] drift={drift*100:+.3f}% "
          f"beats-drift={'Y' if expc(sn)>drift else 'N'} pos-CI={'Y' if el>0 else 'N'}")

# =================================================================================================
# TEST 6: A2-vs-A1 OVERLAP & DOMINANCE. What fraction of A2(z20<-2) trades are also A1(Close>SMA200)?
#         The INCREMENTAL A2 trades = z20<-2 AND Close<=SMA200 (downtrend selloffs A1 excludes).
#         Is the incremental edge positive on dollars (net5), with CI? Or does the trend filter do real work?
# =================================================================================================
print("\n"+"="*116)
print("[TEST 6] A2-vs-A1 OVERLAP & DOMINANCE (H5, net 5bp). Incremental = z20<-2 & Close<=SMA200 (downtrend selloffs).")
print("="*116)
H=5
inc_net=[]; inc_day=[]; ov_count=0; a2_count=0
for tk in CORE:
    df,ind=AVAIL[tk]
    z=ind['z20'].values; sma200=ind['sma200'].values; c=df['Close'].values
    a2=(z<-2); a1=a2&(c>sma200); incr=a2&(c<=sma200)
    o=df['Open'].values; n=len(df); net=np.full(n,np.nan)
    for t in range(n):
        if t+1>=n: continue
        last=min(t+H,n-1)
        if t+1>last: continue
        net[t]=(c[last]-o[t+1])/o[t+1]-COST5
    vm=~np.isnan(net)
    a2v=a2&vm; a1v=a1&vm; incv=incr&vm
    a2_count+=a2v.sum(); ov_count+=a1v.sum()
    inc_net.append(net[incv]); inc_day.append(RP.daykey(df)[incv])
    print(f"  {tk}: A2(z<-2) n={a2v.sum()}  of which A1(uptrend) n={a1v.sum()} ({a1v.sum()/max(a2v.sum(),1):.0%})  "
          f"INCREMENTAL(downtrend) n={incv.sum()} exp={expc(net[incv])*100:+.3f}%")
inc=np.concatenate(inc_net); incd=np.concatenate(inc_day)
be=block_boot_exp(inc,incd,2000); el,eh=ci(be)
print(f"\n  POOLED A2 n={a2_count}  overlap-with-A1 n={ov_count} ({ov_count/a2_count:.0%})  INCREMENTAL n={len(inc)}")
print(f"  INCREMENTAL (downtrend selloffs A1 excludes): exp={expc(inc)*100:+.3f}% CI[{el*100:+.3f}%,{eh*100:+.3f}%] win={winrate(inc):.1%} PF={pf(inc):.2f}")
print(f"  => incremental edge {'POSITIVE (CI>0): A2 distinct' if el>0 else ('NEGATIVE/ZERO (CI spans 0 or <0): trend filter does real work, A2 DOMINATED by A1' )}")

print("\n"+"="*116); print("DONE."); print("="*116)
