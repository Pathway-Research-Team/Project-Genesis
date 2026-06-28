# [options-economist 2026-06-23] MEASURE Candidate #1 dispersion double-surface wedge in vol points.
# Reason: quantify ATM bid-ask as a fraction of vega (=> vol points) on the index (QQQ) and on single-name
#         components, to size the round-trip cost of a vega-neutral dispersion trade vs the historical
#         implied-correlation mean-reversion magnitude.
# Revisit: stable; component chains are sparse in cache (sample estimate flagged).
import os, glob, numpy as np, pandas as pd
C='ml/experiments/.cache'

def atm_spread_volpts(ch, dte_target=30):
    """At the ~ATM strike of the nearest expiry to dte_target, return (iv, bidask_$, est_vega, spread_in_vol_pts).
       vega per 1.0 vol (i.e. 100 vol pts) ~ S*sqrt(T)*0.3989 ; per 1 vol pt = that/100."""
    ch=ch.copy(); ch=ch[ch.bid>0]
    if 'underlying_price' not in ch or len(ch)==0: return None
    S=float(ch['underlying_price'].median())
    if 'exp' in ch.columns:
        # pick expiry nearest 30 dte not available without trade date; just take the expiry with most strikes
        e=ch.exp.value_counts().idxmax(); ch=ch[ch.exp==e]
    calls=ch[ch.right.astype(str).str.startswith(('C','c'))|(ch.right=='CALL')]
    if len(calls)==0: calls=ch[ch.right=='C']
    if len(calls)==0: return None
    calls=calls.iloc[(calls.strike-S).abs().argsort()[:1]]
    r=calls.iloc[0]; ba=float(r.ask)-float(r.bid); iv=float(r.get('iv', r.get('implied_vol', np.nan)))
    # rough vega assuming T~30/365 (we don't have T per row here; flag as estimate)
    T=30/365.0; vega_per_volpt=S*np.sqrt(T)*0.3989/100.0
    return dict(S=S, iv=iv, bidask=ba, vega_per_volpt=vega_per_volpt, spread_volpts=ba/vega_per_volpt if vega_per_volpt>0 else np.nan)

print("=== ATM bid-ask in VOL POINTS (round-trip = 2x one-way cross) ===\n")
# Index: QQQ
qf=sorted(glob.glob(f'{C}/optchain_QQQ_*.parquet'))[-1]
q=pd.read_parquet(qf); r=atm_spread_volpts(q)
print(f"QQQ (index, {os.path.basename(qf)}): S={r['S']:.1f} iv~{r['iv']:.3f} ATM bid-ask ${r['bidask']:.3f} "
      f"vega/volpt ${r['vega_per_volpt']:.3f} => one-way spread {r['spread_volpts']:.2f} vol pts, round-trip {2*r['spread_volpts']:.2f}")
# Components: use ec_ single names (sparse, near-dated) — read the most recent non-empty per name, ATM call
for tk in ['AAPL','NVDA','MSFT','META','AMZN']:
    fs=sorted([f for f in glob.glob(f'{C}/ec_{tk}_*.parquet') if os.path.getsize(f)>2500])
    if not fs: 
        fs=sorted([f for f in glob.glob(f'{C}/optchain_{tk}_*.parquet') if os.path.getsize(f)>2500])
    if not fs: print(f"{tk}: no chain"); continue
    df=pd.read_parquet(fs[-1])
    # normalize right column
    if 'right' in df: df['right']=df['right'].astype(str).str[0]
    rr=atm_spread_volpts(df)
    if rr is None or not np.isfinite(rr['spread_volpts']): print(f"{tk}: unusable"); continue
    print(f"{tk:5s}: S={rr['S']:.1f} iv~{rr['iv']:.3f} ATM bid-ask ${rr['bidask']:.3f} vega/volpt ${rr['vega_per_volpt']:.3f} "
          f"=> one-way {rr['spread_volpts']:.2f} vol pts, round-trip {2*rr['spread_volpts']:.2f}")
