"""[calibration-regime-scientist 2026-06-19] [4] A&B agreement + does gamma add OVER the cutoff?
A&B agreement: a day where BOTH early(prob_a) and late(prob_b) are high-conf SAME direction.
Test option win for the LATE option on agreement days vs non-agreement high-conf late days.
Residual gamma: within cutoff>=0.85, does neg-gamma still lift EXPECTANCY beyond random-drop?
"""
import os, glob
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
        rows.append(dict(ticker=r.ticker,day=r.day,prob=r.prob,label=r.label,opt_pnl=p,
                         dir=1 if r.right=='C' else -1,date=pd.to_datetime(r.day,format='%Y%m%d')))
    return pd.DataFrame(rows)

# Direction calls from the FULL deleaked pred parquets (all days, not just option-entry days)
pe=pd.read_parquet(os.path.join(CACHE,'v6_preds_early_deleaked.parquet'))
pl=pd.read_parquet(os.path.join(CACHE,'v6_preds_late_deleaked.parquet'))
pe['date']=pd.to_datetime(pe['day']); pl['date']=pd.to_datetime(pl['day'])
# agreement key: ticker+date where both early&late high-conf and same pred_dir
m=pe.merge(pl,on=['ticker','day'],suffixes=('_e','_l'))
m['both_hc']=m['highconf_e']&m['highconf_l']
m['agree']=m['both_hc']&(m['pred_dir_e']==m['pred_dir_l'])
agree_keys=set(zip(m[m['agree']]['ticker'],m[m['agree']]['day']))
print(f"[4] A&B AGREEMENT: of {m['both_hc'].sum()} both-high-conf day-tickers, {m['agree'].sum()} AGREE direction "
      f"({m[m['both_hc']]['agree'].mean()*100:.0f}% of both-hc)")

dl=build('late')
dl['key']=list(zip(dl['ticker'],dl['day']))
dl['agree']=dl['key'].apply(lambda k:k in agree_keys)
hcl=dl[(dl['prob']>=0.75)|(dl['prob']<=0.25)]

def boot(x,days,reps=2000):
    days=np.asarray(days); x=np.asarray(x); ud=np.unique(days); ms=[]
    for _ in range(reps):
        s=RNG.choice(ud,len(ud),replace=True); ms.append(np.concatenate([x[days==d] for d in s]).mean())
    return np.percentile(ms,[2.5,97.5])

def rep(name,sub):
    if len(sub)<8: print(f'  {name:<24} n={len(sub):3d} UNDERPOWERED'); return
    x=sub['opt_pnl'].values; lo,hi=boot(x,sub['date'].values)
    print(f'  {name:<24} n={len(sub):3d} optWin={np.mean(x>0)*100:4.1f}% exp={x.mean()*100:+6.1f}% CI95[{lo*100:+.1f},{hi*100:+.1f}] {">0" if lo>0 else ""}')

print("\nLATE option, conditioned on early/late AGREEMENT:")
rep('AGREE (both hc same dir)',hcl[hcl['agree']])
rep('NOT-agree high-conf late',hcl[~hcl['agree']])

# Random-drop null for agreement
fw=(hcl[hcl['agree']]['opt_pnl'].values>0).mean(); k=int(hcl['agree'].sum())
x=(hcl['opt_pnl'].values>0).astype(float); ws=[RNG.choice(x,k,replace=False).mean() for _ in range(4000)]
lo,md,hi=np.percentile(ws,[2.5,50,97.5])
print(f"  C1 random-drop to n={k}: optWin band [{lo*100:.1f},{hi*100:.1f}] -> "
      f"{'BEATS null' if fw>hi else 'INSIDE null band'}")

# Residual gamma within cutoff>=0.85 (late) on EXPECTANCY
def attach_gamma(df):
    g={tk:None for tk in['SPY','QQQ','IWM']}
    for tk in g:
        fp=os.path.join(CACHE,f'gex_history_{tk}.parquet')
        if os.path.exists(fp):
            gg=pd.read_parquet(fp); gg.index=pd.to_datetime(gg.index.astype(int).astype(str),format='%Y%m%d'); g[tk]=gg.sort_index()
    out=[]
    for r in df.itertuples():
        pg=np.nan
        for src in (g.get(r.ticker),g['SPY']):
            if src is None: continue
            past=src[src.index<r.date]
            if len(past): pg=past['gex'].values[-1]; break
        out.append(pg)
    df=df.copy(); df['prev_gex']=out; return df
dl=attach_gamma(dl)
c85=dl[(dl['prob']>=0.85)|(dl['prob']<=0.15)]
print(f"\n[residual] within LATE cutoff>=0.85 (n={len(c85)}): does neg-gamma add EXPECTANCY?")
rep('  cutoff85 NEG-gamma',c85[c85['prev_gex']<0])
rep('  cutoff85 POS-gamma',c85[c85['prev_gex']>=0])

# [calibration-regime-scientist 2026-06-19] Conditional option-win tests on V6 high-conf 2026 OOS days.
# Reason: gamma-sign / VIX / A&B-agreement gates fail the M2 random-drop + cutoff nulls; cutoff is the lever.
# Revisit: re-run when QQQ/IWM gamma backfill completes and a 2021-2025 walk-forward exists.
