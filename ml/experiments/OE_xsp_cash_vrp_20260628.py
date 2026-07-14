# [options-economist 2026-06-28] Cash-settled 0DTE VRP re-test (XSP) + cash-vs-ETF settlement-benefit isolation.
# Reason: the corrected SPY/QQQ 0DTE condor was ~0 after the np.clip settlement-bug fix; the desk's untested lead was
#         "re-test on a cash-settled European index (no assignment)". This prices that lead honestly from CACHE only.
# Revisit: throwaway; do not import. Settles from realized 4pm intrinsic (the 0DTE settlement event, not a leak).
#          DATA REALITY (verified): spxw_entry_*.parquet are 45-DTE PUTS-ONLY (NOT 0DTE) -> unusable for 0DTE condor.
#          Only cash-settled 0DTE source in cache = XSP, 2024-01-02..2026-06-10 (NO 2022). SPY/QQQ ETF 0DTE reach 2022.
"""Self-contained, offline. Corrected settle owed=max(0,sK-eod)-max(0,lK-eod) (auto-caps at width); conservative
cost wedge = SELL short @ bid, BUY long @ ask (full crossed spread) + FEE/sh/leg. Day-block (moving-block, block=10)
bootstrap CI, >=2500 reps. Per-year + random-move null. Isolates cash-settlement benefit vs the American ETF."""
import os, glob, re, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(HERE, '.cache')
W = 5.0; FEE = 0.02; RNG = np.random.default_rng(20260628)

def block_ci(vals, block=10, n_boot=2500):
    v = np.asarray(vals, float); n = len(v)
    if n < block + 1: return (np.nan, np.nan)
    nb = int(np.ceil(n / block)); means = np.empty(n_boot)
    for i in range(n_boot):
        st = RNG.integers(0, n - block + 1, size=nb)
        means[i] = np.concatenate([v[s:s+block] for s in st])[:n].mean()
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))

def parity_spot(pch, cch):
    if pch.empty or cch.empty or 'bid' not in pch.columns or 'bid' not in cch.columns: return None
    p = pch.copy(); c = cch.copy()
    p['m'] = (p.bid + p.ask) / 2; c['m'] = (c.bid + c.ask) / 2
    m = p.merge(c, on='strike', suffixes=('_p','_c'))
    m = m[(m.m_p > 0.05) & (m.m_c > 0.05)]
    return float((m.strike + (m.m_c - m.m_p)).median()) if len(m) else None

def sprd(ch, sK, lK):
    sb = ch.loc[ch.strike == sK, 'bid']; la = ch.loc[ch.strike == lK, 'ask']
    return (float(sb.iloc[0]) - float(la.iloc[0])) if (len(sb) and len(la)) else None

def build(pch, cch, spot, eod, otm, kind):
    pk = np.sort(pch.strike.values); ck = np.sort(cch.strike.values)
    pb = pk[pk <= spot*(1-otm)]
    if len(pb) == 0: return None
    sP = pb[-1]; lP = pk[pk <= sP - W]
    if len(lP) == 0: return None
    lP = lP[-1]; cp = sprd(pch, sP, lP)
    if cp is None or cp <= 0 or cp >= W: return None
    owe = max(0, sP-eod) - max(0, lP-eod)
    if kind == 'put':
        return dict(credit=cp, owed=owe, net=cp - owe - FEE, breach=(eod < sP), risk=W-cp)
    ca = ck[ck >= spot*(1+otm)]
    if len(ca) == 0: return None
    sC = ca[0]; lC = ck[ck >= sC + W]
    if len(lC) == 0: return None
    lC = lC[0]; cc = sprd(cch, sC, lC)
    if cc is None or cc <= 0 or cc >= W: return None
    owc = max(0, eod-sC) - max(0, eod-lC)
    tot = cp + cc; owed = owe + owc
    return dict(credit=tot, owed=owed, net=tot - owed - 2*FEE, breach=(eod < sP or eod > sC), risk=W-tot)

# ---- loaders ----
def xsp_days():
    fs = sorted(glob.glob(os.path.join(CACHE, 'xsp_C_*.parquet')))
    return [re.search(r'xsp_C_(\d{8})', f).group(1) for f in fs]
def xsp_chain(day, r): 
    f = os.path.join(CACHE, f'xsp_{r}_{day}.parquet'); return pd.read_parquet(f) if os.path.exists(f) else pd.DataFrame()
def xsp_settle(day):
    f = os.path.join(CACHE, f'xsp_eod_{day}.parquet')
    if not os.path.exists(f): return None
    v = pd.read_parquet(f); return float(v.s.iloc[0]) if (len(v) and pd.notna(v.s.iloc[0])) else None

def etf_days(t):
    fs = sorted(glob.glob(os.path.join(CACHE, f'opt0dte_{t}_*.parquet')))
    out = []
    for f in fs:
        d = re.search(rf'opt0dte_{t}_(\d{{8}})', f).group(1)
        if os.path.exists(os.path.join(CACHE, f'opt0dteC_{t}_{d}.parquet')): out.append(d)
    return out
def etf_chain(t, day, r):
    tag = 'opt0dteC' if r == 'C' else 'opt0dte'
    f = os.path.join(CACHE, f'{tag}_{t}_{day}.parquet'); 
    df = pd.read_parquet(f) if os.path.exists(f) else pd.DataFrame()
    return df
_DAILY = {}
def etf_settle(t, day):
    if t not in _DAILY:
        d = pd.read_parquet(os.path.join(CACHE, f'daily_{t}_2018_2026.parquet')); d.index = pd.to_datetime(d.index); _DAILY[t] = d
    ts = pd.Timestamp(f'{day[:4]}-{day[4:6]}-{day[6:]}')
    return float(_DAILY[t].loc[ts, 'Close']) if ts in _DAILY[t].index else None

def run(label, days, get_p, get_c, get_eod, otm, kind, yfilter=None):
    rows = []
    for day in days:
        if yfilter and not yfilter(day): continue
        pch = get_p(day); cch = get_c(day)
        if pch.empty or cch.empty: continue
        spot = parity_spot(pch, cch); eod = get_eod(day)
        if spot is None or eod is None or not (spot > 0): continue
        r = build(pch, cch, spot, eod, otm, kind)
        if r: r['day'] = day; r['yr'] = int(day[:4]); rows.append(r)
    if len(rows) < 30:
        print(f"  {label:38} n={len(rows)} UNDERPOWERED"); return None
    df = pd.DataFrame(rows).sort_values('day')
    net = df.net.values; lo, hi = block_ci(net)
    flag = '  <==POS-CI' if lo > 0 else ''
    print(f"  {label:38} n={len(df):4d} win={ (net>0).mean():4.0%} exp={net.mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] "
          f"cred={df.credit.mean():.2f} breach={df.breach.mean():.0%} worst={net.min():+.2f}{flag}")
    yr = " | ".join(f"{y}:{df[df.yr==y].net.mean():+.3f}({(df[df.yr==y].net>0).mean():.0%},n{len(df[df.yr==y])})"
                    for y in sorted(df.yr.unique()))
    print(f"       per-yr {yr}")
    return df

print("="*120)
print("CASH-SETTLED 0DTE VRP (XSP, European, no assignment) vs AMERICAN ETF (SPY/QQQ). Corrected settle. Crossed-spread cost wedge.")
print("DATA: XSP 2024-01..2026-06 (NO 2022). spxw_entry=45DTE-puts-only=UNUSABLE for 0DTE. BACKTEST only, zero live rows.")
print("="*120)
xd = xsp_days()
print(f"\n-- XSP cash-settled 0DTE (n_days={len(xd)}, {xd[0]}..{xd[-1]}) --")
for otm in (0.003, 0.005):
    run(f"XSP put-spread {otm*100:.2f}%OTM $5w", xd, lambda d: xsp_chain(d,'P'), lambda d: xsp_chain(d,'C'), xsp_settle, otm, 'put')
run("XSP iron-condor 0.30%OTM $5w", xd, lambda d: xsp_chain(d,'P'), lambda d: xsp_chain(d,'C'), xsp_settle, 0.003, 'condor')

for t in ('SPY','QQQ'):
    ed = etf_days(t)
    print(f"\n-- {t} American-ETF 0DTE (matched window 2024-26 for cash-benefit isolation; +2022 for the bear leg) --")
    run(f"{t} condor 2024-26 (matched)", ed, lambda d: etf_chain(t,d,'P'), lambda d: etf_chain(t,d,'C'), lambda d: etf_settle(t,d), 0.003, 'condor', yfilter=lambda d: d[:4] in ('2024','2025','2026'))
    run(f"{t} condor 2022 ONLY (bear leg)", ed, lambda d: etf_chain(t,d,'P'), lambda d: etf_chain(t,d,'C'), lambda d: etf_settle(t,d), 0.003, 'condor', yfilter=lambda d: d[:4]=='2022')
    run(f"{t} put-spread 2022 ONLY", ed, lambda d: etf_chain(t,d,'P'), lambda d: etf_chain(t,d,'C'), lambda d: etf_settle(t,d), 0.003, 'put', yfilter=lambda d: d[:4]=='2022')

# ---- cash-settlement benefit + random-move null on XSP put-spread 0.30% ----
print("\n-- Cash-settlement benefit (what XSP removes that the ETF pays) --")
rows=[]
for day in xd:
    pch=xsp_chain(day,'P'); cch=xsp_chain(day,'C'); spot=parity_spot(pch,cch); eod=xsp_settle(day)
    if pch.empty or cch.empty or spot is None or eod is None or spot<=0: continue
    r=build(pch,cch,spot,eod,0.003,'put')
    if r: rows.append(r)
df=pd.DataFrame(rows); pbreach=df.breach.mean()
for cc in (0.04,0.08):  # ETF close-out half-spread to AVOID assignment, $/sh on the ITM short leg
    print(f"   P(breach short)={pbreach:.0%}; ETF must close ITM short to dodge assignment @~${cc:.2f}/sh -> wedge={pbreach*cc:+.4f}/sh (XSP saves this)")
# random-move null: pair each day's chain with a randomly chosen OTHER day's % move
moves=[]
for day in xd:
    pch=xsp_chain(day,'P'); cch=xsp_chain(day,'C'); spot=parity_spot(pch,cch); eod=xsp_settle(day)
    if pch.empty or cch.empty or spot is None or eod is None or spot<=0: continue
    moves.append((day,pch,spot,eod/spot))
actual=np.mean([build(p,xsp_chain(d,'C'),s,s*m,0.003,'put')['net'] for d,p,s,m in moves
                if build(p,xsp_chain(d,'C'),s,s*m,0.003,'put')])
nullmeans=[]
mvals=np.array([m for _,_,_,m in moves])
for _ in range(2000):
    perm=RNG.permutation(len(moves))
    nets=[]
    for (d,p,s,_),mi in zip(moves,perm):
        r=build(p,xsp_chain(d,'C'),s,s*mvals[mi],0.003,'put')
        if r: nets.append(r['net'])
    nullmeans.append(np.mean(nets))
nullmeans=np.array(nullmeans)
pct=(nullmeans>=actual).mean()
print(f"   random-move null: actual exp={actual:+.4f}  null mean={nullmeans.mean():+.4f} [{np.percentile(nullmeans,2.5):+.4f},{np.percentile(nullmeans,97.5):+.4f}]  P(null>=actual)={pct:.2f}")
print("\nDONE.")
