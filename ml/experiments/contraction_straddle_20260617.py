# [edge-prosecutor 2026-06-17] Throwaway falsification harness: "Contraction -> modeled ATM straddle" (non-directional long-vol)
# Reason: lab proved contraction->expansion mechanism REAL but direction-agnostic (killed/2026-06-17_inside-bar-nr7-continuation.md);
#         this prosecutes whether the EXPANSION (move size) clears a MODELED ATM-straddle breakeven net of cost.
# Revisit: replace MODELED-PROXY straddle cost (BS + proxy IV + proxy spread/slip from opt_breakeven_cycle01.py)
#          with real NBBO option chain; until then a PASS is at-most WATCHLIST, a FAIL is a clean KILL.
#
# HONESTY: ZERO real options/IV/chain data. Straddle premium = Black-Scholes ATM, proxy IV {SPY .13 / QQQ .18 / IWM .22},
#          proxy spread {0DTE 6% / weekly 5%}, slip 1% per leg. Numbers are a MODELED PROXY, not a sourced backtest.
# Leakage-safe: contraction detected on COMPLETED bar t; straddle opened at bar t+1 OPEN; exit at t+1+N close or session close.
import sys, glob, json
import numpy as np, pandas as pd
from math import log, sqrt, erf, exp

np.random.seed(13)

# ---------------- MODELED-PROXY straddle cost model (from opt_breakeven_cycle01.py) ----------------
def norm_cdf(x): return 0.5*(1+erf(x/sqrt(2)))
def bs_call(S,K,T,sig,r=0.0):
    if T<=0 or sig<=0: return max(S-K,0.0)
    d1=(log(S/K)+(r+0.5*sig*sig)*T)/(sig*sqrt(T)); d2=d1-sig*sqrt(T)
    return S*norm_cdf(d1)-K*exp(-r*T)*norm_cdf(d2)
def bs_put(S,K,T,sig,r=0.0):
    if T<=0 or sig<=0: return max(K-S,0.0)
    d1=(log(S/K)+(r+0.5*sig*sig)*T)/(sig*sqrt(T)); d2=d1-sig*sqrt(T)
    return K*exp(-r*T)*norm_cdf(-d2)-S*norm_cdf(-d1)

YEAR_MIN = 252*390.0
PROXY_IV   = {'SPY':0.13,'QQQ':0.18,'IWM':0.22}    # annualized ATM IV (PROXY, unsourced)
SPREAD_PCT = {'0DTE':0.06,'weekly':0.05}           # bid/ask as % of mid premium, PER LEG round-trip = half each side
SLIP_PCT   = 0.01                                   # per-leg slip, each side
WEEKLY_DTE_DAYS = 3

# A straddle = long call + long put, both ATM at K=entry spot S.
# Entry cost paid (per straddle) = (call_mid + put_mid) * (1 + spread/2 + slip)   [pay ask+slip on BOTH legs]
# Exit value collected           = (call_exit + put_exit) * (1 - spread/2 - slip) [hit bid-slip on BOTH legs]
# 0DTE exit -> intrinsic only (T_exit=0). weekly -> BS residual time value at remaining T.
def straddle_pnl_pct(S, S_exit, hold_min, struct, iv):
    """Return PnL as a fraction of premium PAID. S=entry spot, S_exit=exit spot."""
    K = S
    if struct=='0DTE':
        T_entry = hold_min/YEAR_MIN
    else:
        T_entry = (WEEKLY_DTE_DAYS*390.0 + hold_min)/YEAR_MIN
    prem0 = bs_call(S,K,T_entry,iv) + bs_put(S,K,T_entry,iv)      # ATM straddle mid at entry
    if prem0 <= 0: return 0.0
    paid = prem0 * (1 + SPREAD_PCT[struct]/2 + SLIP_PCT)
    if struct=='0DTE':
        exit_val = max(S_exit-K,0.0) + max(K-S_exit,0.0)          # = |S_exit-K| intrinsic
    else:
        T_exit = max(T_entry - hold_min/YEAR_MIN, 1e-9)
        exit_val = bs_call(S_exit,K,T_exit,iv) + bs_put(S_exit,K,T_exit,iv)
    collected = exit_val * (1 - SPREAD_PCT[struct]/2 - SLIP_PCT)
    return (collected - paid)/paid

# ---------------- data loaders (all RTH, completed-bar discipline) ----------------
def load_min(ticker):
    if ticker=='SPY':
        files = sorted(glob.glob('/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache/min_SPY_20??-01-01_20??-12-31.parquet'))
        files += ['/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache/min_SPY_2026-01-01_2026-06-10.parquet']
        dfs=[pd.read_parquet(f) for f in files]
        df=pd.concat(dfs).sort_index()
        df=df[~df.index.duplicated(keep='first')]
    else:
        df=pd.read_parquet(f'/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache/min_{ticker}_2019-06-01_2026-06-10.parquet').sort_index()
        df=df[~df.index.duplicated(keep='first')]
    # RTH only 09:30-15:59 (session close bar handled separately)
    df=df.between_time('09:30','16:00')
    return df

def resample(df, tf):
    rule={'5m':'5min','15m':'15min'}[tf]
    o=df['Open'].resample(rule, label='left', closed='left').first()
    h=df['High'].resample(rule, label='left', closed='left').max()
    l=df['Low'].resample(rule, label='left', closed='left').min()
    c=df['Close'].resample(rule, label='left', closed='left').last()
    bars=pd.DataFrame({'Open':o,'High':h,'Low':l,'Close':c}).dropna()
    bars=bars.between_time('09:30','15:59')
    bars['date']=bars.index.date
    return bars

# ---------------- contraction detectors (on COMPLETED bar) ----------------
def mark_contraction(bars, kind):
    h=bars['High'].values; l=bars['Low'].values; rng=h-l
    n=len(bars); sig=np.zeros(n,bool)
    if kind=='IB':       # inside bar: high<prevHigh AND low>prevLow
        for i in range(1,n):
            if h[i]<h[i-1] and l[i]>l[i-1]: sig[i]=True
    elif kind in ('NR4','NR7'):
        w={'NR4':4,'NR7':7}[kind]
        for i in range(w-1,n):
            if rng[i]==rng[i-w+1:i+1].min(): sig[i]=True
    # never signal on the last bar of the day (no t+1 entry available)
    dates=bars['date'].values
    for i in range(n):
        if i==n-1 or dates[i]!=dates[i+1]: sig[i]=False
    return sig

# ---------------- build trades ----------------
def build_trades(bars, sig, hold_bars, to_close, ticker, struct):
    """For each contraction bar t (completed), enter straddle at t+1 OPEN, exit at t+1+hold close OR session close.
       Returns list of dicts with pnl_pct (of premium), date, year."""
    idx=bars.index; O=bars['Open'].values; C=bars['Close'].values
    dates=bars['date'].values; n=len(bars)
    iv=PROXY_IV[ticker]
    # bar duration in minutes
    bar_min={'5m':5,'15m':15}
    trades=[]
    sig_i=np.where(sig)[0]
    for t in sig_i:
        ent=t+1
        if ent>=n or dates[ent]!=dates[t]:  # entry must be same day, exists
            continue
        S=O[ent]                              # enter at NEXT bar open (leakage-safe)
        # exit index
        if to_close:
            # last bar of that day
            j=ent
            while j+1<n and dates[j+1]==dates[ent]: j+=1
            ex=j
        else:
            ex=min(ent+hold_bars-1, n-1)
            if dates[ex]!=dates[ent]:
                # clamp to last bar of day
                j=ent
                while j+1<n and dates[j+1]==dates[ent]: j+=1
                ex=j
        S_exit=C[ex]
        held_bars=ex-ent+1
        hold_min=held_bars*({'5m':5,'15m':15}[bars.attrs['tf']])
        pnl=straddle_pnl_pct(S,S_exit,hold_min,struct,iv)
        trades.append(dict(date=str(dates[ent]), year=pd.Timestamp(dates[ent]).year,
                           pnl=pnl, move_pct=abs(S_exit-S)/S))
    return trades

# ---------------- random-entry null (same straddle, random bar, same hold) ----------------
# OPTIMIZED: PnL of a random entry depends only on its entry bar -> precompute PnL per eligible bar ONCE,
# then bootstrap by sampling indices (no Black-Scholes in the inner loop). Mathematically identical null.
def _precompute_entry_pnls(bars, hold_bars, to_close, ticker, struct):
    O=bars['Open'].values; C=bars['Close'].values; dates=bars['date'].values
    n=len(bars); iv=PROXY_IV[ticker]; bm={'5m':5,'15m':15}[bars.attrs['tf']]
    # last bar index of each day (for to_close)
    last_of_day=np.empty(n,dtype=int)
    j=n-1
    for i in range(n-1,-1,-1):
        if i==n-1 or dates[i+1]!=dates[i]: j=i
        last_of_day[i]=j
    elig=[]; pnls=[]
    for t in range(n-1):
        if dates[t+1]!=dates[t]: continue   # need same-day next bar to enter
        ent=t+1
        if to_close:
            ex=last_of_day[ent]
        else:
            ex=min(ent+hold_bars-1,n-1)
            if dates[ex]!=dates[ent]: ex=last_of_day[ent]
        held=ex-ent+1
        pnls.append(straddle_pnl_pct(O[ent],C[ex],held*bm,struct,iv))
        elig.append(t)
    return np.array(pnls)

def random_null(bars, n_signals, hold_bars, to_close, ticker, struct, n_draws=2000):
    pnl_vec=_precompute_entry_pnls(bars, hold_bars, to_close, ticker, struct)
    if len(pnl_vec)==0: return np.array([0.0])
    means=np.empty(n_draws)
    for d in range(n_draws):
        means[d]=np.random.choice(pnl_vec, size=n_signals, replace=True).mean()
    return means

# ---------------- day-clustered (block) bootstrap CI on per-trade pnl ----------------
def day_block_ci(trades, iters=1000):
    if not trades: return (None,None,None)
    df=pd.DataFrame(trades)
    by_day={d:g['pnl'].values for d,g in df.groupby('date')}
    days=list(by_day.keys())
    obs=df['pnl'].mean()
    means=np.empty(iters)
    for i in range(iters):
        samp=np.random.choice(days, size=len(days), replace=True)
        vals=np.concatenate([by_day[d] for d in samp])
        means[i]=vals.mean()
    return obs, np.percentile(means,2.5), np.percentile(means,97.5)

def summarize(trades):
    if not trades: return None
    df=pd.DataFrame(trades); p=df['pnl'].values
    wins=p[p>0]; losses=p[p<=0]
    win_rate=(p>0).mean()
    avgW=wins.mean() if len(wins) else 0.0
    avgL=losses.mean() if len(losses) else 0.0
    pf=(wins.sum()/abs(losses.sum())) if len(losses) and losses.sum()!=0 else np.inf
    exp_=p.mean()
    # equity / maxDD on the per-trade pnl-of-premium stream (unit notional per trade)
    eq=np.cumsum(p); peak=np.maximum.accumulate(eq); dd=(eq-peak)
    maxDD=dd.min()
    return dict(n=len(p), win_rate=win_rate, avgW=avgW, avgL=avgL, pf=pf, exp=exp_,
                maxDD=maxDD, med_move=np.median(df['move_pct'].values))

# ---------------- INTRADAY driver ----------------
def run_intraday(tickers, tf, kind, struct, hold_bars, to_close, label):
    all_trades=[]; per_ticker={}; null_pvals={}
    for tk in tickers:
        df=load_min(tk)
        bars=resample(df, tf); bars.attrs['tf']=tf
        sig=mark_contraction(bars, kind)
        tr=build_trades(bars, sig, hold_bars, to_close, tk, struct)
        per_ticker[tk]=summarize(tr)
        # random null per ticker
        if tr:
            obs=np.mean([x['pnl'] for x in tr])
            null=random_null(bars, len(tr), hold_bars, to_close, tk, struct, n_draws=1500)
            pval=(null>=obs).mean()
            null_pvals[tk]=(obs, np.percentile(null,2.5), np.percentile(null,97.5), pval)
        all_trades+=tr
    s=summarize(all_trades)
    obs,lo,hi=day_block_ci(all_trades, iters=1000)
    # pooled random null
    return dict(label=label, summary=s, ci=(obs,lo,hi), per_ticker=per_ticker, null=null_pvals, trades=all_trades)

# ---------------- DAILY NR7 -> next-session straddle ----------------
def load_daily(tk):
    p=f'/Users/caylanwilcox/code/Project-Genesis/ml/experiments/confluence/.cache/daily_{tk}_2004-01-01_2026-06-16.parquet'
    if not glob.glob(p):
        p=f'/Users/caylanwilcox/code/Project-Genesis/ml/experiments/confluence/.cache/daily_{tk}_2004-01-01_2026-06-10.parquet'
    df=pd.read_parquet(p)
    df=df[df.index>= '2010-01-01']
    return df

def run_daily(tickers, kind, struct, label):
    all_trades=[]; per_ticker={}; null_pvals={}
    for tk in tickers:
        df=load_daily(tk)
        h=df['High'].values; l=df['Low'].values; o=df['Open'].values; c=df['Close'].values
        rng=h-l; n=len(df); idx=df.index
        sig=np.zeros(n,bool)
        if kind=='NR7':
            for i in range(6,n):
                if rng[i]==rng[i-6:i+1].min(): sig[i]=True
        elif kind=='IB':
            for i in range(1,n):
                if h[i]<h[i-1] and l[i]>l[i-1]: sig[i]=True
        elif kind=='NR4':
            for i in range(3,n):
                if rng[i]==rng[i-3:i+1].min(): sig[i]=True
        iv=PROXY_IV[tk]
        trades=[]
        for t in np.where(sig)[0]:
            if t+1>=n: continue
            S=o[t+1]          # enter next session OPEN (leakage-safe; signal on completed daily bar t)
            S_exit=c[t+1]     # exit next session close
            # daily straddle: weekly-ish proxy with ~1 day hold; use 'weekly' struct, hold_min ~ 390
            pnl=straddle_pnl_pct(S,S_exit,390.0,struct,iv)
            trades.append(dict(date=str(idx[t+1].date()), year=idx[t+1].year, pnl=pnl, move_pct=abs(S_exit-S)/S))
        per_ticker[tk]=summarize(trades)
        # random null: random next-session entries (precompute per-bar PnL once, then bootstrap indices)
        if trades:
            obs=np.mean([x['pnl'] for x in trades])
            pnl_vec=np.array([straddle_pnl_pct(o[t+1], c[t+1], 390.0, struct, iv) for t in range(n-1)])
            means=np.array([np.random.choice(pnl_vec, size=len(trades), replace=True).mean() for _ in range(2000)])
            null_pvals[tk]=(obs, np.percentile(means,2.5), np.percentile(means,97.5), (means>=obs).mean())
        all_trades+=trades
    s=summarize(all_trades)
    obs,lo,hi=day_block_ci(all_trades, iters=1000)
    return dict(label=label, summary=s, ci=(obs,lo,hi), per_ticker=per_ticker, null=null_pvals, trades=all_trades)

def year_by_year(trades):
    df=pd.DataFrame(trades)
    out={}
    for y,g in df.groupby('year'):
        out[int(y)]=(len(g), float(g['pnl'].mean()))
    return out

def pr(res, struct):
    s=res['summary']; obs,lo,hi=res['ci']
    print(f"\n### {res['label']}  [struct={struct}]")
    if s is None: print("  no trades"); return
    print(f"  n={s['n']}  winrate(profitable straddles)={s['win_rate']*100:.1f}%  avgW={s['avgW']*100:+.1f}%  avgL={s['avgL']*100:+.1f}%  PF={s['pf']:.2f}")
    print(f"  EXPECTANCY/trade={s['exp']*100:+.2f}% of premium   day-block CI95=[{lo*100:+.2f}%, {hi*100:+.2f}%]   maxDD(unit)={s['maxDD']:.2f}  medMove={s['med_move']*100:.3f}%")
    for tk,(o2,l2,h2,p) in res['null'].items():
        pt=res['per_ticker'][tk]
        print(f"    {tk}: obs={o2*100:+.2f}%  randNull95=[{l2*100:+.2f}%,{h2*100:+.2f}%]  p(null>=obs)={p:.3f}  | exp/t={pt['exp']*100:+.2f}% n={pt['n']}")
    yb=year_by_year(res['trades'])
    print("  year-by-year exp/t:", {y:f"{v[1]*100:+.2f}%(n{v[0]})" for y,v in sorted(yb.items())})

if __name__=='__main__':
    TICK=['SPY','QQQ','IWM']
    print("="*110)
    print("CONTRACTION -> MODELED ATM STRADDLE  (NON-DIRECTIONAL long-vol)  -- MODELED-PROXY options cost, UNSOURCED IV")
    print(f"  PROXY_IV={PROXY_IV}  SPREAD={SPREAD_PCT}  SLIP={SLIP_PCT}  | metric=straddle PnL as % of premium paid")
    print("  Leakage-safe: signal on completed bar t, enter t+1 open, exit t+1+N close / session close. No forward peek.")
    print("="*110)

    RESULTS={}
    # ---- INTRADAY 0DTE-style: hold to session close (the natural straddle horizon) ----
    for tf in ['15m','5m']:
        for kind in ['IB','NR7']:
            r=run_intraday(TICK, tf, kind, '0DTE', hold_bars=None, to_close=True,
                           label=f"INTRADAY {kind} {tf} -> hold to session close (0DTE)")
            pr(r,'0DTE'); RESULTS[f"{kind}_{tf}_close_0DTE"]=r

    # ---- INTRADAY fixed-hold sweep (a few bars) ----
    for tf,holds in [('15m',[4,8]),('5m',[6,12])]:
        for kind in ['NR7']:
            for hb in holds:
                r=run_intraday(TICK, tf, kind, '0DTE', hold_bars=hb, to_close=False,
                               label=f"INTRADAY {kind} {tf} -> hold {hb} bars (0DTE)")
                pr(r,'0DTE'); RESULTS[f"{kind}_{tf}_hold{hb}_0DTE"]=r

    # ---- DAILY NR7 -> next-session straddle (weekly proxy) ----
    for kind in ['NR7','IB','NR4']:
        r=run_daily(TICK, kind, 'weekly', label=f"DAILY {kind} -> next-session straddle (weekly proxy, 2010-2026)")
        pr(r,'weekly'); RESULTS[f"daily_{kind}_weekly"]=r

    # save compact json for the writeup
    out={}
    for k,r in RESULTS.items():
        s=r['summary']; obs,lo,hi=r['ci']
        out[k]=dict(n=s['n'] if s else 0, exp=s['exp'] if s else None, win=s['win_rate'] if s else None,
                    pf=s['pf'] if s else None, ci=[lo,hi], maxDD=s['maxDD'] if s else None,
                    null={tk:dict(obs=v[0],p=v[3]) for tk,v in r['null'].items()},
                    yby={int(y):v[1] for y,v in year_by_year(r['trades']).items()} if r['trades'] else {})
    json.dump(out, open('/Users/caylanwilcox/code/Project-Genesis/ml/experiments/contraction_straddle_20260617.json','w'), indent=1)
    print("\nsaved -> contraction_straddle_20260617.json")
