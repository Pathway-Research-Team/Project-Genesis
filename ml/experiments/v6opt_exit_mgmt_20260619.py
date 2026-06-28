# [options-economist 2026-06-19] Path-aware EXIT-MANAGEMENT sim on cached ATM 0DTE quotes (EARLY head).
# Reason: foundation = naked ATM hold-to-close wins only 56%; test whether intraday TP/SL/decay-stop
#         raises realized OPTION win-rate without killing the +59%/trade convexity. NO new fetches.
# Revisit: re-run on de-leaked LATE head once its strikes are fetched; this is throwaway research only.
import os, numpy as np, pandas as pd
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache')
e = pd.read_parquet(os.path.join(CACHE, 'v6_opt_entries.parquet'))

def load_path(r):
    fp = os.path.join(CACHE, f"v6oq_{r.ticker}_{r.day}_{int(r.strike)}_{r.right}.parquet")
    if not os.path.exists(fp): return None
    q = pd.read_parquet(fp)
    q = q[(q['bid'] > 0) & (q['ask'] > 0)].dropna(subset=['min']).copy()
    q = q[q['min'] >= '10:00']
    if len(q) < 2: return None
    return q

def sim(strategy, **kw):
    """Return per-trade pnl% under an exit rule. Entry = first ask >=10:00 (what you PAY).
       Mark-to-market intraday at BID (what you'd RECEIVE if you exit). Final exit at last bid."""
    out = []
    for r in e.itertuples():
        q = load_path(r)
        if q is None: continue
        entry = float(q['ask'].iloc[0])
        if entry <= 0: continue
        bids = q['bid'].values.astype(float)
        # ret path vs entry, marked at bid (conservative: you exit by hitting the bid)
        ret = (bids - entry) / entry
        if strategy == 'hold':
            pnl = ret[-1]
        elif strategy == 'tp':
            tp = kw['tp']; hit = np.where(ret >= tp)[0]
            pnl = tp if len(hit) else ret[-1]   # if TP touched at bid, you fill ~there; else close
        elif strategy == 'tp_sl':
            tp, sl = kw['tp'], kw['sl']
            pnl = None
            for x in ret:
                if x >= tp: pnl = tp; break
                if x <= -sl: pnl = -sl; break
            if pnl is None: pnl = ret[-1]
        elif strategy == 'trail':
            # trailing stop: once up >= arm, exit if bid falls back give% from running max
            arm, give = kw['arm'], kw['give']
            run = -1e9; pnl = None
            for x in ret:
                run = max(run, x)
                if run >= arm and x <= run - give:
                    pnl = x; break
            if pnl is None: pnl = ret[-1]
        elif strategy == 'time':
            # hard exit at a fixed clock time (decay-avoidance), else close
            cut = kw['cut']
            sub = q[q['min'] <= cut]
            pnl = ((float(sub['bid'].iloc[-1]) - entry) / entry) if len(sub) else ret[-1]
        out.append(dict(ticker=r.ticker, right=r.right, pnl=pnl))
    return pd.DataFrame(out)

def stats(d, name):
    x = d['pnl'].values
    rng = np.random.default_rng(7)
    b = [np.mean(rng.choice(x, len(x), replace=True)) for _ in range(3000)]
    print(f"{name:28s} n={len(x):3d} win={np.mean(x>0)*100:4.1f}%  exp={x.mean()*100:+6.1f}%  "
          f"med={np.median(x)*100:+6.1f}%  avgW={x[x>0].mean()*100:+6.1f}% avgL={x[x<0].mean()*100:+6.1f}%  "
          f"CI[{np.percentile(b,2.5)*100:+5.1f},{np.percentile(b,97.5)*100:+5.1f}]")

print("V6 EARLY high-conf 0DTE — exit-management sweep (cached ATM Theta quotes, entry@10:00 ask, MTM@bid)\n")
stats(sim('hold'), 'hold-to-close (baseline)')
for tp in (0.25, 0.40, 0.50, 0.75, 1.00):
    stats(sim('tp', tp=tp), f'TP +{int(tp*100)}%')
for tp, sl in [(0.50,0.40),(0.75,0.50),(1.00,0.50),(0.50,0.30)]:
    stats(sim('tp_sl', tp=tp, sl=sl), f'TP+{int(tp*100)}/SL-{int(sl*100)}')
for arm, give in [(0.40,0.25),(0.50,0.30),(0.75,0.40)]:
    stats(sim('trail', arm=arm, give=give), f'trail arm{int(arm*100)}/give{int(give*100)}')
for cut in ('14:00','14:30','15:00','15:30'):
    stats(sim('time', cut=cut), f'time-exit @{cut}')

# --- realism + robustness pass on the two lead exits (appended) ---
def sim_haircut(strategy, slip=0.05, **kw):
    """Apply a slippage haircut to intraday-touched exits (TP/trail fill WORSE than the level by `slip`
       of premium). Close exits already use the real last bid (no extra haircut)."""
    out=[]
    for r in e.itertuples():
        q=load_path(r)
        if q is None: continue
        entry=float(q['ask'].iloc[0])
        if entry<=0: continue
        bids=q['bid'].values.astype(float); ret=(bids-entry)/entry
        if strategy=='trail':
            arm,give=kw['arm'],kw['give']; run=-1e9; pnl=None; touched=False
            for x in ret:
                run=max(run,x)
                if run>=arm and x<=run-give:
                    pnl=x-slip; touched=True; break
            if pnl is None: pnl=ret[-1]
        elif strategy=='tp':
            tp=kw['tp']; hit=np.where(ret>=tp)[0]
            pnl=(tp-slip) if len(hit) else ret[-1]
        out.append(dict(ticker=r.ticker,right=r.right,pnl=pnl))
    return pd.DataFrame(out)

def robust(d,name):
    x=np.sort(d['pnl'].values)
    print(f"  {name}: full exp {x.mean()*100:+.1f}% | drop-top5 {x[:-5].mean()*100:+.1f}% | "
          f"drop-top10 {x[:-10].mean()*100:+.1f}% | drop-top20 {x[:-20].mean()*100:+.1f}%")

print("\n--- REALISM: 5%-premium slippage haircut on intraday-touched exits ---")
stats(sim_haircut('trail', slip=0.05, arm=0.75, give=0.40), 'trail75/40 +5% slip')
stats(sim_haircut('tp',    slip=0.05, tp=0.75),              'TP+75% +5% slip')
print("\n--- ROBUSTNESS: drop-top-winners (lottery-carry check) ---")
robust(sim('trail', arm=0.75, give=0.40), 'trail75/40')
robust(sim('tp', tp=0.75), 'TP+75%')
robust(sim('hold'), 'hold-to-close')
