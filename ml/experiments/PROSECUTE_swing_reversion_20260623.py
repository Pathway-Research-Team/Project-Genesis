# [edge-prosecutor 2026-06-23] Swing long-reversion (multi-day hold) prosecution: 3 triggers.
# [edge-prosecutor 2026-06-23] RULING: ALL THREE swing reversion triggers KILLED on the underlying (0/72 cells).
# Reason: best cells beat random-window null on raw mean but FAIL Sharpe-vs-B&H and CI-lo>0; bounce reverses in 2020/2022.
# Revisit: stable. Re-open only with a new data class, never more daily price-action cells on the triplet.
# Reason: kill-or-keep gate on the UNDERLYING bounce signal BEFORE any options layer.
# Revisit: stable; throwaway. Reuses daily_dip_lib data/metric machinery (leakage-safe).
"""
PROSECUTES three swing long-bounce triggers on SPY/QQQ/IWM (daily bars 2003-09-10..2026-06-18),
honest D+1-OPEN entry, multi-day hold, DOLLARS net of fair cost:

  T1  pure oversold (NO uptrend filter): RSI(14)<30 OR z20<-2   [refs killed dip-in-uptrend]
  T2  capitulation drop: Close/Close[-lb]-1 <= thr  (lb in {3,5}, thr in {-5%,-7%,-10%})  [PRIORITY/fresh]
  T3  gap-down-then-reclaim: Open <= prevClose*(1-g) AND Close > prevClose  (g in {1%,2%})

DECISIVE BENCHMARKS (never bracket/win-rate as evidence):
  A) per-trade & annualized DOLLAR expectancy net of cost
  B) beat BUY-AND-HOLD on Sharpe (single-position timer vs always-invested B&H, same span)
  C) beat a RANDOM-SAME-LENGTH-WINDOW null  <-- subtracts drift (longer holds capture more drift)
  D) autocorrelation-honest CIs: EPISODE-dedup + block bootstrap (the dip died on naive IID CIs)
  E) per-year incl crash years 2008/2020/2022 shown separately

COST: 2bp round-trip on the UNDERLYING (matches dip gauntlet; options layer is downstream & only
      makes cost WORSE via spread+theta, so an underlying that fails here is dead).
"""
import os, sys, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily_dip_lib as L

COST = 0.0002          # 2bp round trip underlying
TICKERS = ['SPY','QQQ','IWM']
SEED = 20260623
rng_global = np.random.default_rng(SEED)

# ------------------------------------------------------------------ indicators
def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0.0); dn = (-d).clip(lower=0.0)
    # Wilder smoothing
    ru = up.ewm(alpha=1/n, adjust=False).mean()
    rd = dn.ewm(alpha=1/n, adjust=False).mean()
    rs = ru / rd.replace(0, np.nan)
    return 100 - 100/(1+rs)

def signal_frame(df):
    out = df.copy()
    c = out['Close']
    out['rsi'] = rsi(c, 14)
    out['sma20'] = c.rolling(20).mean()
    out['std20'] = c.rolling(20).std(ddof=0)
    out['z20'] = (c - out['sma20'])/out['std20']
    out['sma200'] = c.rolling(200).mean()
    out['ret3'] = c/c.shift(3)-1.0
    out['ret5'] = c/c.shift(5)-1.0
    out['prevC'] = c.shift(1)
    out['valid'] = out['z20'].notna() & out['rsi'].notna()
    return out

# ------------------------------------------------------------------ trigger boolean masks
def trig_oversold(sf):
    return (sf['valid']) & ((sf['rsi'] < 30) | (sf['z20'] < -2))
def trig_capitulation(sf, lb, thr):
    col = 'ret3' if lb==3 else 'ret5'
    return (sf['valid']) & (sf[col] <= thr)
def trig_gap_reclaim(sf, g):
    return (sf['valid']) & (sf['Open'] <= sf['prevC']*(1-g)) & (sf['Close'] > sf['prevC'])

# ------------------------------------------------------------------ episode dedup
def dedup_episodes(positions, min_gap):
    """Collapse signal-day positions into independent episodes: keep the FIRST signal of any
    cluster, then skip any further signal within min_gap trading days. min_gap = hold_days
    (overlapping holds share the same forward window -> not independent)."""
    positions = np.sort(np.asarray(positions))
    kept = []
    last = -10**9
    for p in positions:
        if p - last >= min_gap:
            kept.append(p); last = p
    return np.array(kept, dtype=int)

# ------------------------------------------------------------------ per-trade nets at honest entry
def nets_at(sf, idxs, hold, cost):
    O = sf['Open'].values; n=len(sf)
    rows=[]
    for t in idxs:
        ep = t+1            # D+1 OPEN (honest)
        xp = t+1+hold       # exit at OPEN hold days after entry
        if xp>=n: continue
        e=O[ep]; x=O[xp]
        if not (e>0 and x>0): continue
        rows.append((t, ep, xp, (x/e-1.0)-cost))
    if not rows: return None
    a=np.array(rows,dtype=float)
    d=sf.index.values
    return {'sig_pos':a[:,0].astype(int),'ret':a[:,3],'entry_date':d[a[:,1].astype(int)]}

# ------------------------------------------------------------------ RANDOM-SAME-LENGTH-WINDOW null
def random_window_null(sf, k, hold, cost, n_draws=5000, seed=SEED):
    """Null = k random entry days (ANY valid day, same hold length, same D+1-open mechanics).
    This subtracts pure drift over a same-length hold. p = P(null mean >= observed mean)."""
    rng = np.random.default_rng(seed)
    O=sf['Open'].values; n=len(sf)
    valid = sf['valid'].values
    pool = np.where(valid)[0]
    pool = pool[(pool+1+hold)<n]
    full=np.full(n,np.nan)
    for t in pool:
        e=O[t+1]; x=O[t+1+hold]
        if e>0 and x>0: full[t]=(x/e-1.0)-cost
    pool=pool[~np.isnan(full[pool])]
    pr=full[pool]
    means=np.empty(n_draws)
    for r in range(n_draws):
        means[r]=np.mean(rng.choice(pr, size=k, replace=len(pr)<k))
    return means, pr

# ------------------------------------------------------------------ block bootstrap CI on episode nets
def block_bootstrap_ci(nets, n_iter=2000, seed=SEED):
    """Episodes already deduped -> they are ~independent, so a simple bootstrap on the deduped
    episode nets IS the autocorrelation-honest CI (each episode = one block). Returns 2.5/97.5."""
    rng=np.random.default_rng(seed)
    n=len(nets)
    if n<3: return (float('nan'),float('nan'))
    bs=np.empty(n_iter)
    for i in range(n_iter):
        bs[i]=np.mean(rng.choice(nets, size=n, replace=True))
    return float(np.percentile(bs,2.5)), float(np.percentile(bs,97.5))

# ------------------------------------------------------------------ single-position equity vs B&H
def timer_vs_bh(sf, mask, hold, cost):
    O=sf['Open'].values; C=sf['Close'].values; sig=mask.values; dates=sf.index; n=len(sf)
    equity=np.ones(n); in_pos=False; ei=xi=-1; epx=0.0; cur=1.0; exposed=np.zeros(n,bool); i=0
    while i<n:
        if not in_pos and sig[i]:
            ep=i+1; xp=i+1+hold
            if ep<n and xp<n and O[ep]>0 and O[xp]>0:
                in_pos=True; ei,xi=ep,xp; epx=O[ep]
        if in_pos and i>=ei:
            if i<xi:
                equity[i]=cur*(C[i]/epx); exposed[i]=True
            else:
                cur=cur*(1.0+((O[xi]/epx-1.0)-cost)); equity[i]=cur; exposed[i]=True; in_pos=False
        else:
            equity[i]=cur
        i+=1
    strat=pd.Series(equity,index=dates)
    bh=L.buy_hold_curve(sf)
    return L.curve_metrics(strat, exposed), L.curve_metrics(bh)

# ------------------------------------------------------------------ per-year incl crash split
def per_year(nets, dates):
    yrs=pd.to_datetime(dates).year
    df=pd.DataFrame({'y':yrs,'r':nets})
    g=df.groupby('y')['r'].agg(['mean','count'])
    return {int(y):{'mean':float(r['mean']),'n':int(r['count'])} for y,r in g.iterrows()}

# ------------------------------------------------------------------ evaluate one trigger config
def evaluate(tk, sf, mask, hold, label):
    pos_all = np.where(mask.values)[0]
    pos_all = pos_all[(pos_all+1+hold) < len(sf)]
    raw_n = len(pos_all)
    # episode dedup: min_gap = hold (non-overlapping forward windows)
    epi = dedup_episodes(pos_all, min_gap=hold)
    nt = nets_at(sf, epi, hold, COST)
    if nt is None or len(nt['ret'])<3:
        return {'tk':tk,'label':label,'hold':hold,'raw_n':raw_n,'epi_n':len(epi),
                'verdict':'INSUFFICIENT-N','mean':None}
    nets=nt['ret']; ep_n=len(nets)
    mean=float(np.mean(nets)); win=float(np.mean(nets>0))
    ci=block_bootstrap_ci(nets)
    # random-same-length-window null on the SAME episode count
    null_means, _ = random_window_null(sf, ep_n, hold, COST)
    p_drift=float((np.sum(null_means>=mean)+1)/(len(null_means)+1))
    null_mean=float(np.mean(null_means)); null_hi=float(np.percentile(null_means,97.5))
    # B&H Sharpe
    sm, bm = timer_vs_bh(sf, mask, hold, COST)
    # per-year
    py=per_year(nets, nt['entry_date'])
    crash={y:py.get(y) for y in (2008,2020,2022)}
    ann = mean * (252.0/hold)   # crude annualized if continuously redeployed
    return {'tk':tk,'label':label,'hold':hold,'raw_n':raw_n,'epi_n':ep_n,
            'mean_pct':mean*100,'win_pct':win*100,'ci_lo_pct':ci[0]*100,'ci_hi_pct':ci[1]*100,
            'ann_pct':ann*100,
            'null_mean_pct':null_mean*100,'null_hi_pct':null_hi*100,'p_drift':p_drift,
            'strat_sharpe':sm['sharpe'],'bh_sharpe':bm['sharpe'],
            'strat_cagr_pct':sm['cagr']*100,'bh_cagr_pct':bm['cagr']*100,
            'strat_maxdd_pct':sm['max_drawdown']*100,'bh_maxdd_pct':bm['max_drawdown']*100,
            'time_in_mkt_pct':sm['time_in_market_pct']*100,
            'crash':crash}

def fmt(r):
    if r.get('verdict')=='INSUFFICIENT-N':
        return f"  {r['tk']:4s} {r['label']:28s} h={r['hold']:>2}  raw={r['raw_n']:>3} epi={r['epi_n']:>3}  >>> INSUFFICIENT-N"
    # KEEP needs: CI-lo>0 AND p_drift<0.05 AND strat_sharpe>bh_sharpe
    keep = (r['ci_lo_pct']>0) and (r['p_drift']<0.05) and (r['strat_sharpe']>r['bh_sharpe'])
    tag = 'KEEP?' if keep else 'KILL'
    cr=r['crash']
    crs=" ".join(f"{y}:{(cr[y]['mean']*100):+.2f}%(n{cr[y]['n']})" if cr[y] else f"{y}:--" for y in (2008,2020,2022))
    return (f"  {r['tk']:4s} {r['label']:28s} h={r['hold']:>2} epi={r['epi_n']:>3} | "
            f"mean={r['mean_pct']:+.2f}% CI[{r['ci_lo_pct']:+.2f},{r['ci_hi_pct']:+.2f}] win={r['win_pct']:.0f}% | "
            f"ann={r['ann_pct']:+.1f}% | nullμ={r['null_mean_pct']:+.2f}% p_drift={r['p_drift']:.3f} | "
            f"Sh strat={r['strat_sharpe']:.2f} vs BH={r['bh_sharpe']:.2f} | "
            f"CAGR {r['strat_cagr_pct']:.1f}vs{r['bh_cagr_pct']:.1f} TIM={r['time_in_mkt_pct']:.0f}% | "
            f"crash[{crs}] >>> {tag}")

def main():
    data={tk:signal_frame(L.load_daily(tk)) for tk in TICKERS}
    results=[]
    print("="*150)
    print("LEAKAGE SELF-CHECK: entry is strictly D+1 OPEN; signal uses Close/RSI/z computed from closes<=D (pandas rolling = trailing).")
    sf=data['SPY']; sp=np.where(trig_capitulation(sf,3,-0.05).values)[0][:1]
    if len(sp):
        D=sp[0]; c=sf['Close'].values
        man=c[D]/c[D-3]-1.0; st=sf['ret3'].values[D]
        print(f"  SPY ret3 at D={pd.Timestamp(sf.index[D]).date()}: stored={st:+.4f} recomp(closes<=D)={man:+.4f} match={abs(man-st)<1e-9} | entry={pd.Timestamp(sf.index[D+1]).date()} (strictly after D)")
    print("="*150)

    print("\n### T1 PURE OVERSOLD (RSI<30 OR z20<-2, NO uptrend filter) -- refs KILLED dip-in-uptrend")
    for tk in TICKERS:
        for hold in [5,10]:
            r=evaluate(tk, data[tk], trig_oversold(data[tk]), hold, 'oversold(rsi30|z-2)')
            results.append(r); print(fmt(r))

    print("\n### T2 CAPITULATION DROP (PRIORITY) -- pre-registered grid lb{3,5} x thr{-5,-7,-10}% x hold{3,5,10}")
    for tk in TICKERS:
        for lb in [3,5]:
            for thr in [-0.05,-0.07,-0.10]:
                for hold in [3,5,10]:
                    r=evaluate(tk, data[tk], trig_capitulation(data[tk],lb,thr), hold, f'drop<={int(thr*100)}%/{lb}d')
                    results.append(r); print(fmt(r))

    print("\n### T3 GAP-DOWN-THEN-RECLAIM (gap{1,2}% close>prevC) x hold{5,10}")
    for tk in TICKERS:
        for g in [0.01,0.02]:
            for hold in [5,10]:
                r=evaluate(tk, data[tk], trig_gap_reclaim(data[tk],g), hold, f'gapdn{int(g*100)}%+reclaim')
                results.append(r); print(fmt(r))

    # multiple-testing context
    n_cells=len(results)
    tested=[r for r in results if r.get('mean_pct') is not None]
    keeps=[r for r in tested if (r['ci_lo_pct']>0 and r['p_drift']<0.05 and r['strat_sharpe']>r['bh_sharpe'])]
    print("\n"+"="*150)
    print(f"MULTIPLE-TESTING CONTEXT: {n_cells} cells evaluated ({len(tested)} with sufficient n). "
          f"At alpha=0.05 expect ~{0.05*len(tested):.1f} false positives by chance. "
          f"Bonferroni alpha = {0.05/max(len(tested),1):.4f}.")
    print(f"Cells passing ALL THREE gates (CI-lo>0 AND p_drift<0.05 AND strat_Sharpe>BH_Sharpe): {len(keeps)}")
    for r in keeps:
        print("   KEEP-CANDIDATE:", fmt(r))
    json.dump(results, open(os.path.join(os.path.dirname(__file__),'PROSECUTE_swing_reversion_20260623.json'),'w'), indent=1, default=str)
    print("="*150)

if __name__=='__main__':
    main()
