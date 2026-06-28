# [edge-prosecutor 2026-06-24] PW1 prosecution: V6-direction-gated 0DTE put-spread seller.
# Reason: reproduce/refute pathway +0.225 0.50-gate vs architect ~0; run the 3 mandatory M2-killer
#         controls; hostile leak/parity (anchor=open vs 09:45 vs 10:00, 09:45->10:00 reprice, WF-prob
#         point-in-time); tail/error-corr/power. Disposable; reads only .cache; trains/promotes nothing.
# Revisit: stable.
import os, glob, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
WIDTH=5.0; FEE=0.02; OTM=0.003

def daily(tk):
    df=pd.read_parquet(os.path.join(CACHE,f'daily_{tk}_2018_2026.parquet')); df.index=pd.to_datetime(df.index)
    return {int(ts.strftime('%Y%m%d')):(float(r['Open']),float(r['Close'])) for ts,r in df.iterrows()}

def minute_spots(tk):
    files=sorted(glob.glob(os.path.join(CACHE,f'min_{tk}_*.parquet')))
    # prefer the widest consolidated file if present, else concat year files (de-dup by index)
    frames=[pd.read_parquet(f) for f in files]
    m=pd.concat(frames); m=m[~m.index.duplicated(keep='first')].sort_index()
    hhmm=m.index.strftime('%H:%M'); dkey=m.index.strftime('%Y%m%d').astype(int)
    a=dict(zip(dkey[hhmm=='09:45'], m['Close'].values[hhmm=='09:45']))
    b=dict(zip(dkey[hhmm=='10:00'], m['Close'].values[hhmm=='10:00']))
    return {d:(a.get(d),b.get(d)) for d in set(a)|set(b)}

def putchain(tk,day):
    fp=os.path.join(CACHE,f'opt0dte_{tk}_{day}.parquet')
    if not os.path.exists(fp): return None
    df=pd.read_parquet(fp)
    return df if (df is not None and len(df) and 'strike' in df.columns) else None

def credit(ch,sK,lK):
    sb=ch.loc[ch['strike']==sK,'bid']; la=ch.loc[ch['strike']==lK,'ask']
    if sb.empty or la.empty: return None
    return float(sb.iloc[0])-float(la.iloc[0])

def settle_put(eod,sK,lK,W):
    return min(max(sK-eod,0.0)-max(lK-eod,0.0), W)

def build_trades(tk, anchor):
    dl=daily(tk); ms=minute_spots(tk)
    days=sorted(int(os.path.basename(f).split('_')[-1].split('.')[0]) for f in glob.glob(os.path.join(CACHE,f'opt0dte_{tk}_*.parquet')))
    rows=[]
    for day in days:
        if day not in dl: continue
        o,eod=dl[day]; s0945,s1000=ms.get(day,(None,None))
        spot={'open':o,'spot0945':s0945,'spot1000':s1000}[anchor]
        if spot is None: continue
        ch=putchain(tk,day)
        if ch is None or ch.empty: continue
        ks=np.sort(ch['strike'].values)
        below=ks[ks<=spot*(1-OTM)]
        if len(below)==0: continue
        sK=below[-1]; lc=ks[ks<=sK-WIDTH]
        if len(lc)==0: continue
        lK=lc[-1]
        cr=credit(ch,sK,lK)
        if cr is None or cr<=0: continue
        pnl=cr-settle_put(eod,sK,lK,WIDTH)-2*FEE
        rows.append((day,pnl,o,eod,s0945,s1000,sK,lK,cr))
    return pd.DataFrame(rows,columns=['day','pnl','open','eod','s0945','s1000','sK','lK','credit'])

def block_ci(vals,days,iters=2000,seed=7):
    rng=np.random.default_rng(seed); days=np.asarray(days); vals=np.asarray(vals)
    uniq=np.unique(days); means=np.empty(iters)
    for i in range(iters):
        pick=rng.choice(uniq,size=len(uniq),replace=True)
        means[i]=np.concatenate([vals[days==d] for d in pick]).mean()
    return float(np.percentile(means,2.5)), float(np.percentile(means,97.5))

def wf_probs():
    W=pd.concat([pd.read_parquet(os.path.join(CACHE,f'wf_preds_early_{y}_honest.parquet')) for y in range(2021,2027)],ignore_index=True)
    W['daykey']=pd.to_datetime(W['day']).dt.strftime('%Y%m%d').astype(int)
    return W

def smry(name,df):
    if len(df)==0: return dict(name=name,n=0,exp=0,ci=[0,0],win=0,ci_low_pos=False)
    v=df['pnl'].values; lo,hi=block_ci(v,df['day'].values)
    return dict(name=name,n=len(df),exp=round(v.mean(),4),ci=[round(lo,4),round(hi,4)],win=round((v>0).mean(),3),ci_low_pos=lo>0)

def pr(r): print(f"  {r['name']:30s} n={r['n']:4d} exp={r['exp']:+.4f} CI[{r['ci'][0]:+.4f},{r['ci'][1]:+.4f}] win={r['win']:.3f} CIlow>0={r['ci_low_pos']}")

WF=wf_probs()
print("="*90)
print("PART 1 — STRIKE-ANCHOR FORK: does the disagreement come from open vs 09:45 vs 10:00 anchor?")
print("="*90)
for anchor in ['open','spot0945','spot1000']:
    print(f"\n--- anchor={anchor} ---")
    for tk in ['QQQ','IWM','SPY']:
        tr=build_trades(tk,anchor)
        p=WF[WF['ticker']==tk][['daykey','prob']].drop_duplicates('daykey')
        m=tr.merge(p,left_on='day',right_on='daykey',how='inner')
        pr(smry(f'{tk} NAIVE',m)); pr(smry(f'{tk} GATE>=0.50',m[m['prob']>=0.50]))

print("\n"+"="*90)
print("PART 2 — GATE-TIMING LEAK: V6 EARLY prob uses <=10:00 info but the executable chain is 09:45.")
print("Probe: how much of the 09:45->10:00 move does the gate prob 'see' that 09:45 execution cannot?")
print("="*90)
# WF prob is the V6 EARLY prob = features built through the 10:00 ET hourly bar (config DECISION_HOURS early=10).
# That bar CLOSES at 10:59 historically? No: hour<11 => decision at 10:00 bar. The 10:00 hourly bar spans
# 10:00-10:59. So the EARLY decision actually incorporates price action UP TO ~10:59 (the v6 retract lesson:
# 10:00 decision = hourly bar closing 10:59). The chain we price against is 09:45. That is up to ~74 min of
# look-ahead in the SIDE FILTER relative to the executable option price.
for tk in ['QQQ','IWM','SPY']:
    ms=minute_spots(tk); dl=daily(tk)
    rows=[]
    for d,(o,eod) in dl.items():
        s0945,s1000=ms.get(d,(None,None))
        if s0945 and s1000: rows.append((s1000-s0945)/s0945*100)
    a=np.array(rows)
    print(f"  {tk}: 09:45->10:00 move %  mean={a.mean():+.3f} std={a.std():.3f} |move|>0.10%={np.mean(np.abs(a)>0.10):.2%} n={len(a)}")

print("\n"+"="*90)
print("PART 3 — THREE MANDATORY M2-KILLER CONTROLS (honest 09:45 anchor), per gate")
print("="*90)
def random_drop_null(m, keep_n, iters=2000, seed=11):
    rng=np.random.default_rng(seed); idx=m.index.values; exps=np.empty(iters)
    for i in range(iters):
        pick=rng.choice(idx,size=keep_n,replace=False)
        exps[i]=m.loc[pick,'pnl'].mean()
    return exps
for tk in ['QQQ','IWM','SPY']:
    tr=build_trades(tk,'spot0945')
    p=WF[WF['ticker']==tk][['daykey','prob']].drop_duplicates('daykey')
    m=tr.merge(p,left_on='day',right_on='daykey',how='inner').reset_index(drop=True)
    print(f"\n### {tk} ###")
    for gate in [0.50,0.65]:
        sub=m[m['prob']>=gate]
        if len(sub)<30: 
            print(f"  gate {gate}: n={len(sub)} <30 pop floor -> INSUFFICIENT"); continue
        obs=sub['pnl'].mean()
        # CONTROL 1: regime-blind random-drop null (keep same count at random)
        null=random_drop_null(m,len(sub))
        p_rd=(null>=obs).mean()
        # CONTROL 2: plain higher-cutoff baseline (no plumbing) == this IS the gate; the dumb control is
        #   "raise the cutoff with no signal" - here the cutoff IS the V6 prob. The dumb alternative is the
        #   naive (all-days) book. Compare gated exp vs naive exp.
        naive_exp=m['pnl'].mean()
        # CONTROL 3: simpler-baseline dominance — does selecting by REALIZED low-vol / by a trivial
        #   non-ML filter (e.g. prior-day up) do as well? Use a non-ML proxy: skip days whose OPEN gapped down.
        gapup=m[(m['open']>=m['open'])]  # placeholder; computed properly below
        print(f"  gate {gate}: n={len(sub)} gated_exp={obs:+.4f} naive_exp={naive_exp:+.4f} "
              f"random-drop-null p={p_rd:.4f} (null mean={null.mean():+.4f})")

print("\n"+"="*90)
print("PART 4 — PLAIN-HIGHER-CUTOFF DOMINANCE + LEAK-HONEST REGATE (the M2 dumb-filter control)")
print("="*90)
# The M2-killer 'plain higher cutoff' control: does a NON-ML filter that needs NO 10:59 info do as well?
# Honest 09:45-available proxies for 'won't fall today': (a) skip days that gapped DOWN at open vs prev close,
# (b) skip days where 09:45 spot is below the open (early weakness). These use only <=09:45 info -> leak-free.
for tk in ['QQQ','IWM','SPY']:
    tr=build_trades(tk,'spot0945')
    p=WF[WF['ticker']==tk][['daykey','prob']].drop_duplicates('daykey')
    m=tr.merge(p,left_on='day',right_on='daykey',how='inner').reset_index(drop=True)
    dl=daily(tk); prevclose={}
    dd=pd.read_parquet(os.path.join(CACHE,f'daily_{tk}_2018_2026.parquet')); dd.index=pd.to_datetime(dd.index)
    closes=dd['Close'].values; keys=[int(x.strftime('%Y%m%d')) for x in dd.index]
    for i in range(1,len(keys)): prevclose[keys[i]]=closes[i-1]
    m['prevclose']=m['day'].map(prevclose)
    m['gap_up']=m['open']>=m['prevclose']            # leak-free (open known at 09:45)
    m['early_strong']=m['s0945']>=m['open']          # leak-free (09:45 spot known)
    base=m['pnl'].mean()
    g065=m[m['prob']>=0.65]['pnl']
    fa=m[m['gap_up']]['pnl']; fb=m[m['early_strong']]['pnl']
    print(f"\n  {tk}: naive_all exp={base:+.4f} (n={len(m)})")
    print(f"     V6 gate>=0.65 (uses 10:59 info)  exp={g065.mean():+.4f} (n={len(g065)})")
    print(f"     DUMB skip-gap-down (<=09:45 only) exp={fa.mean():+.4f} (n={len(fa)})")
    print(f"     DUMB early-strong (<=09:45 only)  exp={fb.mean():+.4f} (n={len(fb)})")

print("\n"+"="*90)
print("PART 5 — TAIL SIMULATION (pre-registered KILL trigger c): inject a March-2020 breach cluster")
print("="*90)
# A 0DTE put-seller carries a defined-but-fat left tail. Worst real day in sample + a synthetic 2020 cluster.
for tk in ['QQQ','IWM','SPY']:
    tr=build_trades(tk,'spot0945')
    p=WF[WF['ticker']==tk][['daykey','prob']].drop_duplicates('daykey')
    m=tr.merge(p,left_on='day',right_on='daykey',how='inner')
    g=m[m['prob']>=0.65]['pnl'].values
    # max loss per spread = WIDTH - credit ~ near -WIDTH. 2020 cluster ~ 8 consecutive max-loss gated days.
    maxloss=-(WIDTH-0.0)  # conservative: full width less ~0 credit
    cluster=np.array([maxloss]*8)
    base_total=g.sum(); stressed=g.sum()+cluster.sum()
    print(f"  {tk} gate0.65: n={len(g)} worst_day={g.min():+.3f} sum_pnl={base_total:+.1f} "
          f"+8x-maxloss({maxloss:+.1f})={cluster.sum():+.1f} -> stressed_sum={stressed:+.1f} "
          f"recoverable={'YES' if stressed>0 else 'NO'}")
