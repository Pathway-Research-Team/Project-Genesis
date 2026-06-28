# [options-economist 2026-06-24] RE-VALIDATION: corrected 0DTE condor settlement on REAL cached chains.
# Reason: confirm the GREENLIGHT criterion for PW3 — corrected settlement reproduces SPY condor ~0 / QQQ marginal
#         and that the np.clip-per-leg formula inflates P&L (the settlement-bug class PW3 deletes).
# Revisit: throwaway; do not import. Settles from realized EOD intrinsic only (no future-peek beyond 4pm close,
#          which IS the 0DTE settlement event — not a leak).
"""Self-contained. Uses cached put chains (opt0dte_{T}_{day}.parquet) + call chains (opt0dteC_{T}_{day}.parquet)
+ daily bars for EOD spot. Fence = 0.30% OTM short, $5 wide, FEE=0.02/sh (matches the audit scripts' constants).
Reports BOTH the BUGGY (np.clip per leg) and CORRECT (np.maximum diff, auto-saturating at W) settlement with
day-block (moving-block) bootstrap CIs so the inflation factor and the corrected verdict are both on the record.
"""
import os, glob, re
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
W = 5.0; FEE = 0.02; OTM = 0.003
RNG = np.random.default_rng(20260624)

def daily(t):
    df = pd.read_parquet(os.path.join(CACHE, f'daily_{t}_2018_2026.parquet'))
    df.index = pd.to_datetime(df.index)
    return df

def cached_days(t):
    out = []
    for f in glob.glob(os.path.join(CACHE, f'opt0dte_{t}_*.parquet')):
        m = re.search(rf'opt0dte_{t}_(\d{{8}})\.parquet', f)
        if m and os.path.exists(os.path.join(CACHE, f'opt0dteC_{t}_{m.group(1)}.parquet')):
            out.append(m.group(1))
    return sorted(out)

def condor_net(t, day, dbar, mode):
    """mode='buggy' (np.clip per leg) or 'correct' (np.maximum diff)."""
    d = pd.Timestamp(f'{day[:4]}-{day[4:6]}-{day[6:]}')
    if d not in dbar.index: return None
    spot = float(dbar.loc[d, 'Open']); eod = float(dbar.loc[d, 'Close'])
    if not (spot > 0): return None
    pch = pd.read_parquet(os.path.join(CACHE, f'opt0dte_{t}_{day}.parquet'))
    cch = pd.read_parquet(os.path.join(CACHE, f'opt0dteC_{t}_{day}.parquet'))
    if pch.empty or cch.empty: return None
    pk = np.sort(pch['strike'].values); ck = np.sort(cch['strike'].values)
    pbelow = pk[pk <= spot*(1-OTM)]; cabove = ck[ck >= spot*(1+OTM)]
    if len(pbelow)==0 or len(cabove)==0: return None
    sP = pbelow[-1]; lP = pk[pk <= sP-W]; sC = cabove[0]; lC = ck[ck >= sC+W]
    if len(lP)==0 or len(lC)==0: return None
    lP = lP[-1]; lC = lC[0]
    def sprd(ch, sK, lK):
        sb = ch.loc[ch['strike']==sK, 'bid']; la = ch.loc[ch['strike']==lK, 'ask']
        if sb.empty or la.empty: return None
        return float(sb.iloc[0]) - float(la.iloc[0])
    cp = sprd(pch, sP, lP); cc = sprd(cch, sC, lC)
    if cp is None or cc is None or cp<=0 or cc<=0: return None
    total = cp + cc
    if mode == 'buggy':
        po = np.clip(sP-eod,0,W) - np.clip(lP-eod,0,W)
        co = np.clip(eod-sC,0,W) - np.clip(eod-lC,0,W)
    else:
        po = max(0,sP-eod) - max(0,lP-eod)
        co = max(0,eod-sC) - max(0,eod-lC)
    net = total - po - co - 2*FEE
    return net

def block_ci(vals, n_boot=5000, block=10):
    vals = np.asarray(vals); n = len(vals)
    if n < block+1: return (np.nan, np.nan)
    nb = int(np.ceil(n/block)); means = np.empty(n_boot)
    for i in range(n_boot):
        starts = RNG.integers(0, n-block+1, size=nb)
        samp = np.concatenate([vals[s:s+block] for s in starts])[:n]
        means[i] = samp.mean()
    return float(np.percentile(means,2.5)), float(np.percentile(means,97.5))

for t in ['SPY','QQQ']:
    dbar = daily(t); days = cached_days(t)
    rows = {'buggy':[], 'correct':[]}
    for day in days:
        for mode in ('buggy','correct'):
            v = condor_net(t, day, dbar, mode)
            if v is not None: rows[mode].append(v)
    print(f"\n=== {t} 0DTE iron condor (0.30% OTM, $5w, FEE={FEE}/sh) — n={len(rows['correct'])} cached days ===")
    for mode in ('buggy','correct'):
        a = np.array(rows[mode]); 
        if len(a)==0: continue
        lo,hi = block_ci(a)
        print(f"  {mode:>8}: exp {a.mean():+.4f}/sh  block-CI[{lo:+.4f},{hi:+.4f}]  win {(a>0).mean():.0%}  total {a.sum():+.1f}  worst {a.min():+.2f}")
    b = np.array(rows['buggy']); c = np.array(rows['correct'])
    if len(b) and len(c):
        print(f"  INFLATION: buggy total {b.sum():+.1f} vs correct {c.sum():+.1f}  =>  {b.sum()/c.sum() if c.sum()!=0 else float('inf'):.2f}x")
