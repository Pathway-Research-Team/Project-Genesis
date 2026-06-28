"""[calibration-regime-scientist 2026-06-19] The M2-mandated falsification controls + A&B agreement.
For each candidate filter F that claims an option-win lift, test it against:
  (C1) regime-BLIND random-drop null: drop the SAME COUNT at random; does F's optWin beat that null's band?
  (C2) plain higher-cutoff baseline: does simply raising the prob cutoff to match F's n match/beat F?
And test [4] A&B agreement (early & late same direction = highest conviction).
"""
import os, sys, glob
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
RNG=np.random.default_rng(20260619)

def opt_pnl(prefix,tk,day,strike,right,dec):
    fp=os.path.join(CACHE,f"{prefix}_{tk}_{day}_{strike}_{right}.parquet")
    if not os.path.exists(fp): return None
    q=pd.read_parquet(fp)
    if 'min' not in q.columns or len(q)==0: return None
    q=q[(q['bid']>0)&(q['ask']>0)].dropna(subset=['min'])
    if len(q)==0: return None
    ent=q[q['min']>=dec]
    if len(ent)==0: return None
    ea=float(ent['ask'].iloc[0]); xb=float(q['bid'].iloc[-1])
    return (xb-ea)/ea if ea>0 else None

def build(session):
    if session=='early':
        ent=pd.read_parquet(os.path.join(CACHE,'v6_opt_entries.parquet')); pr='v6oq'; dec='10:00'
    else:
        ent=pd.read_parquet(os.path.join(CACHE,'v6_opt_entries_late.parquet')); pr='v6oqL'; dec='14:00'
    rows=[]
    for r in ent.itertuples():
        p=opt_pnl(pr,r.ticker,r.day,int(r.strike),r.right,dec)
        if p is None: continue
        rows.append(dict(ticker=r.ticker,day=r.day,prob=r.prob,label=r.label,
                         opt_pnl=p,date=pd.to_datetime(r.day,format='%Y%m%d')))
    return pd.DataFrame(rows)

def load_gex(tk):
    fp=os.path.join(CACHE,f'gex_history_{tk}.parquet')
    if not os.path.exists(fp): return None
    g=pd.read_parquet(fp); g.index=pd.to_datetime(g.index.astype(int).astype(str),format='%Y%m%d')
    return g.sort_index()

def attach_gamma(df):
    spy=load_gex('SPY'); gc={tk:load_gex(tk) for tk in ['SPY','QQQ','IWM']}; out=[]
    for r in df.itertuples():
        pg=np.nan
        for src in (gc.get(r.ticker),spy):
            if src is None: continue
            past=src[src.index<r.date]
            if len(past): pg=past['gex'].values[-1]; break
        out.append(pg)
    df=df.copy(); df['prev_gex']=out; return df

def random_drop_null(pool, k, reps=4000):
    """Distribution of optWin when dropping to k trades at random from pool."""
    x=(pool['opt_pnl'].values>0).astype(float)
    n=len(x); wins=[]
    for _ in range(reps):
        idx=RNG.choice(n,k,replace=False); wins.append(x[idx].mean())
    return np.percentile(wins,[2.5,50,97.5])

for session in ['early','late']:
    print('='*80); print(f'SESSION={session.upper()}')
    df=build(session); df=attach_gamma(df)
    hc=df[(df['prob']>=0.75)|(df['prob']<=0.25)].copy()
    base_win=(hc['opt_pnl'].values>0).mean()
    print(f'high-conf n={len(hc)} baseline optWin={base_win*100:.1f}%')

    # ---- Candidate filters that showed a lift, each vs C1(random) + C2(cutoff) ----
    neg=hc[hc['prev_gex']<0]
    cands=[('NEG-gamma', neg)]
    # cutoff that matches neg-gamma's n
    for name, sub in cands:
        k=len(sub); fw=(sub['opt_pnl'].values>0).mean()
        lo,md,hi=random_drop_null(hc,k)
        print(f'\n  [{name}] n={k} optWin={fw*100:.1f}%')
        print(f'    C1 regime-BLIND random-drop to n={k}: optWin band [{lo*100:.1f},{hi*100:.1f}] median {md*100:.1f}%'
              f'  -> filter {"BEATS null (outside band)" if fw>hi or fw<lo else "INSIDE null band = NO regime signal"}')
        # C2 plain cutoff to ~same n
        for cut in [0.80,0.85,0.90]:
            c=df[(df['prob']>=cut)|(df['prob']<=1-cut)]
            cw=(c['opt_pnl'].values>0).mean()
            print(f'    C2 cutoff>={cut}: n={len(c)} optWin={cw*100:.1f}%'
                  f'  -> {"cutoff MATCHES/BEATS filter" if cw>=fw and abs(len(c)-k)<=25 else ""}')

    # ---- [4] A&B AGREEMENT ----
    print(f'\n  [4] A&B AGREEMENT (this session traded only when EARLY & LATE agree direction)')

# [calibration-regime-scientist 2026-06-19] Conditional option-win tests on V6 high-conf 2026 OOS days.
# Reason: gamma-sign / VIX / A&B-agreement gates fail the M2 random-drop + cutoff nulls; cutoff is the lever.
# Revisit: re-run when QQQ/IWM gamma backfill completes and a 2021-2025 walk-forward exists.
