# [calibration-regime-scientist 2026-06-24] PW1 side-filter: is EARLY prob MONOTONE in the up-day rate?
# Reason: a side-filter (sell put only if prob>=cut) needs rank-ordering, not calibration. Verify the gate
#         actually separates up-days from down-days, and at WHICH cut the down-day (breach-risk) rate collapses.
# Revisit: stable throwaway desk script.
import pandas as pd, numpy as np, os
CACHE='ml/experiments/.cache'; YEARS=[2021,2022,2023,2024,2025,2026]; TICKERS=['SPY','QQQ','IWM']
def load():
    fr=[]
    for y in YEARS:
        f=f'{CACHE}/wf_preds_early_{y}_honest.parquet'
        if os.path.exists(f):
            d=pd.read_parquet(f); d['year']=y; fr.append(d)
    return pd.concat(fr,ignore_index=True)
df=load()
print("EARLY head — up-day rate (label==1, i.e. close>=open) by prob bin, pooled 2021-2026")
bins=[0,0.25,0.40,0.50,0.55,0.60,0.65,0.70,0.75,1.01]
for tk in TICKERS:
    s=df[df.ticker==tk]
    print(f"\n=== {tk}  (n={len(s)}, base up-rate={s.label.mean():.3f}) ===")
    s=s.assign(bin=pd.cut(s.prob,bins,right=False))
    g=s.groupby('bin',observed=True).agg(n=('label','size'),uprate=('label','mean'))
    print(g.to_string())
    # cumulative up-rate at/above each gate cut (this is the side-filter's actual selection)
    print("  gate>=cut: n_kept   up-rate_kept   (down-day rate = breach-risk proxy)")
    for cut in [0.50,0.55,0.60,0.65,0.70]:
        k=s[s.prob>=cut]
        if len(k): print(f"    >={cut:.2f}:  n={len(k):4d}  up={k.label.mean():.3f}  down={1-k.label.mean():.3f}")
