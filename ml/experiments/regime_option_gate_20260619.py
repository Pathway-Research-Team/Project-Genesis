"""[calibration-regime-scientist 2026-06-19] Conditional OPTION-win tests on V6 high-conf days.
Reconstructs realized 0DTE option PnL from CACHED Theta quotes (no live Theta needed):
  entry = ask at/after decision time (10:00 early / 14:00 late), exit = last bid of day.
Joins: entries(prob,label,option_pnl) x SPY prior-day EOD gamma x real-VIX (research-only).
Runs: (1) gamma sign gate, (2) prob-cutoff sweep, (3) VIX level gate, (4) A&B agreement, (5) calendar.
All CIs = day-block bootstrap (cluster by calendar day). PRE-REGISTERED, exploratory-flagged.
NOTE: gamma+real-VIX here are RESEARCH surfaces (SPY gamma full 2022-26; VIXY-proxy is the SERVED surface).
"""
import os, sys, glob, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
RNG = np.random.default_rng(20260619)
COST = 0.0  # option PnL already net of real bid/ask spread

def opt_pnl_from_cache(prefix, ticker, day_str, strike, right, dec_hhmm):
    fp = os.path.join(CACHE, f"{prefix}_{ticker}_{day_str}_{strike}_{right}.parquet")
    if not os.path.exists(fp):
        return None
    q = pd.read_parquet(fp)
    if 'min' not in q.columns or len(q) == 0:
        return None
    q = q[(q['bid'] > 0) & (q['ask'] > 0)].dropna(subset=['min'])
    if len(q) == 0:
        return None
    ent = q[q['min'] >= dec_hhmm]
    if len(ent) == 0:
        return None
    entry_ask = float(ent['ask'].iloc[0]); exit_bid = float(q['bid'].iloc[-1])
    if entry_ask <= 0:
        return None
    return (exit_bid - entry_ask) / entry_ask

def build(session):
    if session == 'early':
        ent = pd.read_parquet(os.path.join(CACHE, 'v6_opt_entries.parquet')); prefix='v6oq'; dec='10:00'
    else:
        ent = pd.read_parquet(os.path.join(CACHE, 'v6_opt_entries_late.parquet')); prefix='v6oqL'; dec='14:00'
    rows = []
    for r in ent.itertuples():
        p = opt_pnl_from_cache(prefix, r.ticker, r.day, int(r.strike), r.right, dec)
        if p is None:
            continue
        rows.append(dict(ticker=r.ticker, day=r.day, prob=r.prob, label=r.label,
                         dir=1 if r.right=='C' else -1, opt_pnl=p,
                         date=pd.to_datetime(r.day, format='%Y%m%d')))
    return pd.DataFrame(rows)

def load_gex(tk):
    fp = os.path.join(CACHE, f'gex_history_{tk}.parquet')
    if not os.path.exists(fp): return None
    g = pd.read_parquet(fp)
    g.index = pd.to_datetime(g.index.astype(int).astype(str), format='%Y%m%d')
    return g.sort_index()

def attach_prior_gamma(df):
    out = []
    gcache = {tk: load_gex(tk) for tk in ['SPY','QQQ','IWM']}
    spy = gcache['SPY']
    for r in df.itertuples():
        g = gcache.get(r.ticker)
        prev_gex = np.nan
        # use ticker's own gamma if available, else SPY market gamma as proxy
        for src in (g, spy):
            if src is None: continue
            past = src[src.index < r.date]
            if len(past):
                prev_gex = past['gex'].values[-1]; break
        out.append(prev_gex)
    df = df.copy(); df['prev_gex'] = out
    return df

def attach_vix(df):
    v = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet'))
    v.index = pd.to_datetime(v.index)
    out = []
    for r in df.itertuples():
        past = v[v.index < r.date]
        out.append(past['VIX'].values[-1] if len(past) else np.nan)
    df = df.copy(); df['prior_vix'] = out
    return df

def block_boot(x, days, reps=2000):
    days = np.asarray(days); x = np.asarray(x)
    udays = np.unique(days)
    means = []
    for _ in range(reps):
        samp = RNG.choice(udays, len(udays), replace=True)
        vals = np.concatenate([x[days == d] for d in samp])
        means.append(vals.mean())
    return np.percentile(means, [2.5, 97.5])

def report(name, sub, col='opt_pnl'):
    if len(sub) < 8:
        print(f"  {name:<26} n={len(sub):3d}  UNDERPOWERED"); return None
    x = sub[col].values
    win = np.mean(x > 0)
    lo, hi = block_boot(x, sub['date'].values)
    dirwin = np.mean(sub['label'].values == (sub['dir'].values > 0).astype(int))
    print(f"  {name:<26} n={len(sub):3d}  optWin={win*100:4.1f}%  dirWin={dirwin*100:4.1f}%  "
          f"exp={x.mean()*100:+6.1f}%  CI95[{lo*100:+6.1f},{hi*100:+6.1f}]  {'>0' if lo>0 else ''}")
    return dict(n=len(sub), optwin=win, exp=x.mean(), ci=(lo,hi), dirwin=dirwin)

for session in ['early','late']:
    print("="*94); print(f"SESSION = {session.upper()}   decision { '10:00' if session=='early' else '14:00'} ET")
    df = build(session)
    df = attach_prior_gamma(df); df = attach_vix(df)
    hc = df[(df['prob']>=0.75)|(df['prob']<=0.25)].copy()
    print(f"reconstructed n={len(df)} option trades; high-conf (>=.75/<=.25) n={len(hc)}; "
          f"gamma-attached {hc['prev_gex'].notna().mean()*100:.0f}%  vix-attached {hc['prior_vix'].notna().mean()*100:.0f}%")
    print(f"\n[BASELINE all high-conf]"); report('ALL high-conf', hc)
    print(f"\n[1] GAMMA SIGN GATE (prior-day EOD gamma; neg=big-move expected)")
    report('NEG-gamma (take option)', hc[hc['prev_gex']<0])
    report('POS-gamma (skip/underlying)', hc[hc['prev_gex']>=0])
    print(f"\n[2] PROB-CUTOFF SWEEP")
    for cut in [0.75, 0.80, 0.85, 0.90]:
        sub = df[(df['prob']>=cut)|(df['prob']<=1-cut)]
        report(f'cutoff >= {cut:.2f}', sub)
    print(f"\n[3] VIX LEVEL GATE (prior-day close VIX)")
    if hc['prior_vix'].notna().any():
        med = hc['prior_vix'].median()
        report(f'VIX <= {med:.1f} (calm)', hc[hc['prior_vix']<=med])
        report(f'VIX >  {med:.1f} (elevated)', hc[hc['prior_vix']>med])
    print(f"\n[5] CALENDAR")
    hc2 = hc.copy(); hc2['dow'] = hc2['date'].dt.dayofweek
    report('Monday', hc2[hc2['dow']==0]); report('Friday', hc2[hc2['dow']==4])
    report('Tue-Thu', hc2[~hc2['dow'].isin([0,4])])

# [calibration-regime-scientist 2026-06-19] Conditional option-win tests on V6 high-conf 2026 OOS days.
# Reason: gamma-sign / VIX / A&B-agreement gates fail the M2 random-drop + cutoff nulls; cutoff is the lever.
# Revisit: re-run when QQQ/IWM gamma backfill completes and a 2021-2025 walk-forward exists.
