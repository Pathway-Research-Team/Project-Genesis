# [edge-prosecutor 2026-06-24] PW5 reliability + leak/control checks behind the calibration null.
"""
Three prosecutorial cross-checks the verdict must survive:

(1) RELIABILITY at the extremes (is V6 actually under-confident, PW5's premise?):
    For each raw-prob bin, compare mean predicted prob vs empirical fraction(label=1).
    If at high prob the empirical rate >= predicted (under-confident) isotonic should PUSH OUT;
    if empirical < predicted (OVER-confident) it would pull in. We report the tail bins.

(2) LEAK CONTROL — purged vs IN-SAMPLE (anti-honest) calibration:
    Re-run the calibrator fit ON THE HELD-OUT YEAR ITSELF (the leak PW5 forbids) and show it
    DOES manufacture a flattering population/acc — proving the purged design is load-bearing,
    and that any in-sample-fit version is dead on arrival.

(3) PLAIN HIGHER-CUTOFF control (the M2-style "no plumbing" baseline):
    Show that simply RAISING the raw cutoff (0.80/0.85) is the only lever that moves acc up,
    at the cost of population — i.e. calibration is not buying anything the cutoff doesn't.
"""
import warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
from sklearn.isotonic import IsotonicRegression
CACHE='ml/experiments/.cache'; YEARS=[2021,2022,2023,2024,2025,2026]; TICKERS=['SPY','QQQ','IWM']

def load(session):
    fr=[]
    for y in YEARS:
        d=pd.read_parquet(f'{CACHE}/wf_preds_{session}_{y}_honest.parquet'); d['year']=y; fr.append(d)
    o=pd.concat(fr,ignore_index=True); o['day']=pd.to_datetime(o['day']); return o

print("="*90); print("(1) RELIABILITY at extreme bins — pooled all tickers/years, per session"); print("="*90)
for s in ['early','late']:
    df=load(s)
    bins=[0.0,0.10,0.20,0.25,0.75,0.80,0.90,1.0]
    print(f"\n-- {s} --   bin[lo,hi)  n   meanPred   empFrac(label=1)   gap(emp-pred)")
    df['b']=pd.cut(df.prob,bins=bins,right=False)
    for iv,g in df.groupby('b',observed=True):
        if len(g)<10: continue
        mp=g.prob.mean(); ef=g.label.mean()
        tail = '<-- LOW tail' if iv.left<0.25 else ('<-- HIGH tail' if iv.left>=0.75 else '')
        print(f"   [{iv.left:.2f},{iv.right:.2f})  {len(g):>4}   {mp:.3f}     {ef:.3f}            {ef-mp:+.3f}  {tail}")

print("\n"+"="*90); print("(2) LEAK CONTROL: in-sample-fit (FORBIDDEN) vs purged-fit, EARLY QQQ pooled 2022-26"); print("="*90)
df=load('early'); 
for mode in ['purged','IN-SAMPLE(leak)']:
    pops=[]; accs=[]
    for y in [2022,2023,2024,2025,2026]:
        cur=df[(df.ticker=='QQQ')&(df.year==y)].copy()
        if mode=='purged':
            prior=df[(df.ticker=='QQQ')&(df.year<y)]
            iso=IsotonicRegression(out_of_bounds='clip',y_min=0,y_max=1); iso.fit(prior.prob,prior.label)
        else:
            iso=IsotonicRegression(out_of_bounds='clip',y_min=0,y_max=1); iso.fit(cur.prob,cur.label)  # LEAK
        pc=iso.predict(cur.prob.values); m=(pc>=0.75)|(pc<=0.25)
        pred=np.where(pc>=0.5,1,-1); corr=(pred[m]==np.where(cur.label.values[m]==1,1,-1))
        pops.append(int(m.sum())); accs.append(corr.mean() if m.sum() else np.nan)
    print(f"  {mode:<16} pooledPop={sum(pops):>4}  meanAcc={np.nanmean(accs):.3f}")

print("\n"+"="*90); print("(3) PLAIN HIGHER-CUTOFF control (no calibration) — LATE pooled 2022-26"); print("="*90)
df=load('late')
for tk in TICKERS:
    d=df[(df.ticker==tk)&(df.year>=2022)]
    print(f"  {tk}:")
    for c in [0.75,0.80,0.85]:
        m=(d.prob>=c)|(d.prob<=(1-c)); pred=np.where(d.prob>=0.5,1,-1)
        corr=(pred[m]==np.where(d.label.values[m]==1,1,-1)); 
        print(f"     cutoff {c:.2f}/{1-c:.2f}: pop={int(m.sum()):>4}  acc={corr.mean():.3f}")
