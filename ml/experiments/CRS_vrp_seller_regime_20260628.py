# [calibration-regime-scientist 2026-06-28] Regime-conditioning the PURE 0DTE put-spread SELLER (no direction gate).
# Reason: dir-gate is dead on the 14-min decision-bar leak (edge-prosecutor) and XSP/ETF VRP is structurally <=0 after
#         costs (options-economist). LAST regime question: does a cheap PIT regime axis carve a subset whose day-block
#         CI-low clears the cost wedge AND beats BOTH binding M2 controls (random-drop null + plain higher-selectivity)?
# Revisit: throwaway; do not import. Entry=open snapshot (verified ~70% nearer open), settle=daily Close (the 0DTE
#          settlement event, not a leak). All regime features PIT at the OPEN: prior-day-complete daily + today's open
#          gap only (daily_bars[-1].o is available at decision time); NO same-day high/low/close touched anywhere.
"""Self-contained, offline, CACHE only. Corrected settlement owed=max(0,sK-eod)-max(0,lK-eod) (auto-caps at W).
Conservative cost wedge baked into net: SELL short @ bid, BUY long @ ask (full crossed spread) + FEE/sh/leg.
PRE-REGISTERED dual-control trigger printed BEFORE results. Day-block (moving-block) bootstrap, block=10, 3000 reps."""
import os, glob, re, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
W=5.0; FEE=0.02; OTM=0.003; RNG=np.random.default_rng(20260628)
BLOCK=10; NBOOT=3000

def block_ci(vals, block=BLOCK, n_boot=NBOOT):
    v=np.asarray(vals,float); n=len(v)
    if n<block+1: return (np.nan,np.nan)
    nb=int(np.ceil(n/block)); means=np.empty(n_boot)
    for i in range(n_boot):
        st=RNG.integers(0,n-block+1,size=nb)
        means[i]=np.concatenate([v[s:s+block] for s in st])[:n].mean()
    return float(np.percentile(means,2.5)), float(np.percentile(means,97.5))

def daily(t):
    d=pd.read_parquet(os.path.join(CACHE,f'daily_{t}_2018_2026.parquet')); d.index=pd.to_datetime(d.index); return d
def days_for(t):
    out=[]
    for f in glob.glob(os.path.join(CACHE,f'opt0dte_{t}_*.parquet')):
        m=re.search(rf'opt0dte_{t}_(\d{{8}})',f)
        if m and os.path.exists(os.path.join(CACHE,f'opt0dteC_{t}_{m.group(1)}.parquet')): out.append(m.group(1))
    return sorted(out)

def putspread_net(t, day, dbar):
    ts=pd.Timestamp(f'{day[:4]}-{day[4:6]}-{day[6:]}')
    if ts not in dbar.index: return None
    spot=float(dbar.loc[ts,'Open']); eod=float(dbar.loc[ts,'Close'])
    if not (spot>0): return None
    pch=pd.read_parquet(os.path.join(CACHE,f'opt0dte_{t}_{day}.parquet'))
    if pch.empty: return None
    pk=np.sort(pch.strike.values); pb=pk[pk<=spot*(1-OTM)]
    if len(pb)==0: return None
    sP=pb[-1]; lP=pk[pk<=sP-W]
    if len(lP)==0: return None
    lP=lP[-1]
    sb=pch.loc[pch.strike==sP,'bid']; la=pch.loc[pch.strike==lP,'ask']
    if sb.empty or la.empty: return None
    credit=float(sb.iloc[0])-float(la.iloc[0])
    if credit<=0 or credit>=W: return None
    owed=max(0,sP-eod)-max(0,lP-eod)
    net=credit-owed-FEE
    return dict(day=day, yr=int(day[:4]), credit=credit, owed=owed, net=net, breach=int(eod<sP))

def pit_rank(s):
    # trailing-252 expanding percentile rank of today's value within the PRIOR 252 obs (no same-day, no future).
    s=s.astype(float); out=np.full(len(s),np.nan)
    a=s.values
    for i in range(len(a)):
        lo=max(0,i-252)
        prior=a[lo:i]
        prior=prior[~np.isnan(prior)]
        if len(prior)>=60 and not np.isnan(a[i]):
            out[i]=(prior<a[i]).mean()
    return pd.Series(out,index=s.index)

def build_panel(t):
    dbar=daily(t); vix=daily('VIXY')
    # PIT daily features computed on the FULL daily series, shifted so only PRIOR-day-complete info is used.
    px=dbar['Close']; logret=np.log(px/px.shift(1))
    feat=pd.DataFrame(index=dbar.index)
    feat['vixy_close']=vix['Close'].reindex(dbar.index).ffill()
    feat['vixy_term']=feat['vixy_close'].rolling(5).mean()/feat['vixy_close'].rolling(20).mean()
    feat['rv10']=logret.rolling(10).std()
    feat['pdr']=(dbar['High']-dbar['Low'])/dbar['Close']
    prior_close=px.shift(1)
    # axes available AT THE OPEN: everything below is shift(1) (prior-day-complete) EXCEPT gap which uses today's open.
    pit={}
    pit['vixy_level']=pit_rank(feat['vixy_close'].shift(1))
    pit['vixy_term'] =pit_rank(feat['vixy_term'].shift(1))
    pit['rv10']      =pit_rank(feat['rv10'].shift(1))
    pit['pdr']       =pit_rank(feat['pdr'].shift(1))
    gapabs=(dbar['Open']/prior_close-1.0).abs()           # today's open vs prior close -> KNOWN at open
    pit['gapabs']    =pit_rank(gapabs)                      # ranked on prior history only (rank fn uses prior 252)
    # is_opex_week: week containing the 3rd Friday
    isopex=pd.Series(0,index=dbar.index)
    for (yy,mm),grp in dbar.groupby([dbar.index.year,dbar.index.month]):
        fris=[d for d in grp.index if d.weekday()==4]
        if len(fris)>=3:
            opx=fris[2]; wk=[d for d in grp.index if (opx-pd.Timedelta(days=opx.weekday()))<=d<=opx]
            for d in wk: isopex.loc[d]=1
    pit['opex']=isopex.astype(float)
    rows=[]
    for day in days_for(t):
        r=putspread_net(t,day,dbar)
        if r is None: continue
        ts=pd.Timestamp(f'{day[:4]}-{day[4:6]}-{day[6:]}')
        for k,v in pit.items(): r[k]=float(v.loc[ts]) if ts in v.index else np.nan
        rows.append(r)
    return pd.DataFrame(rows).sort_values('day').reset_index(drop=True)

# ---------------- PRE-REGISTERED DUAL-CONTROL TRIGGER (stated BEFORE any result is read) ----------------
print("="*118)
print("PRE-REGISTERED TRIGGER (CRS, 2026-06-28). Pure 0DTE put-spread SELLER, 0.30%OTM $5w, crossed-spread+FEE in net.")
print("Cost-wedge margin = +0.000/sh on the ALREADY-cost-loaded net (crossed spread+FEE are inside net; no double-count).")
print("A regime subset SURVIVES iff ALL of:")
print("  (0) n>=30 days AND spans >=2 calendar years;")
print("  (1) day-block CI-low (block=10, 3000 reps) > +0.000/sh;")
print("  (2) BEATS Control A (regime-BLIND random-drop, equal count, 1000 draws): gated mean > A's 95th-pct mean")
print("      AND gated CI-low > A's 95th-pct CI-low  [refutes population-shrinkage];")
print("  (3) BEATS Control B (plain higher-selectivity, SAME count, NO regime plumbing = keep top-n by entry credit):")
print("      gated mean >= Control-B mean  [refutes 'a dumber single-knob filter does as well', the M2 control-2].")
print("Else -> CERTIFIED NULL. ~11 subsets/ticker searched; a lone marginal pass is treated as a multiple-testing artifact.")
print("="*118)

AXES=['vixy_level','vixy_term','rv10','pdr','gapabs']  # continuous -> HIGH(rank>=.66)/LOW(rank<=.34); +opex binary
def control_A(net_all, n, draws=1000):
    means=[]; lows=[]
    for _ in range(draws):
        idx=RNG.choice(len(net_all),size=n,replace=False)
        sub=net_all[idx]; means.append(sub.mean()); lo,_=block_ci(sub); lows.append(lo)
    return np.percentile(means,95), np.percentile(lows,95)

def eval_subset(df, mask, label, net_all, credit_all):
    sub=df[mask]
    if len(sub)<30 or sub.yr.nunique()<2:
        print(f"  {label:26} n={len(sub):4d} yrs={sub.yr.nunique()} -> SKIP (floor)"); return False
    net=sub.net.values; lo,hi=block_ci(net); mean=net.mean()
    a_mean95,a_low95=control_A(net_all,len(sub))
    # Control B: top-n by entry credit (regime-blind, plumbing-free seller selectivity)
    order=np.argsort(-credit_all); bidx=order[:len(sub)]; bmean=net_all[bidx].mean()
    passC=(len(sub)>=30 and sub.yr.nunique()>=2); pass1=lo>0.0
    pass2=(mean>a_mean95) and (lo>a_low95); pass3=(mean>=bmean)
    surv=passC and pass1 and pass2 and pass3
    print(f"  {label:26} n={len(sub):4d} win={(net>0).mean():4.0%} exp={mean:+.4f} CI[{lo:+.4f},{hi:+.4f}] breach={sub.breach.mean():.0%}"
          f" | A95(mean/low)={a_mean95:+.4f}/{a_low95:+.4f} B={bmean:+.4f} | "
          f"{'SURVIVE' if surv else 'null'}({int(pass1)}{int(pass2)}{int(pass3)})")
    return surv

for t in ('QQQ','SPY'):
    print(f"\n################## {t} 0DTE put-spread seller ##################")
    df=build_panel(t)
    net_all=df.net.values; credit_all=df.credit.values
    lo,hi=block_ci(net_all)
    yr=" | ".join(f"{y}:{df[df.yr==y].net.mean():+.3f}(n{len(df[df.yr==y])})" for y in sorted(df.yr.unique()))
    print(f"  BASELINE (ungated)        n={len(df):4d} win={(df.net>0).mean():4.0%} exp={net_all.mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] breach={df.breach.mean():.0%}")
    print(f"     per-yr {yr}")
    any_surv=False
    for ax in AXES:
        hi_m=df[ax]>=0.66; lo_m=df[ax]<=0.34
        any_surv|=eval_subset(df,hi_m,f"{ax} HIGH(>=.66)",net_all,credit_all)
        any_surv|=eval_subset(df,lo_m,f"{ax} LOW(<=.34)",net_all,credit_all)
    any_surv|=eval_subset(df,df['opex']>0.5,"opex-week",net_all,credit_all)
    any_surv|=eval_subset(df,df['opex']<0.5,"non-opex-week",net_all,credit_all)
    print(f"  >>> {t}: {'A REGIME SUBSET SURVIVED' if any_surv else 'CERTIFIED NULL (no subset cleared all 3 controls)'}")
print("\nDONE.")
