# [inventor 2026-06-17] SALVAGE: keep the RSI14(hourly)<30 LONG ENTRY, find an EXIT that beats buy&hold net 5bp.
# Context: purged adjudication KILLED the old bracket (tp0.5/sl2.0/H12) exit -- it posts ~86.9% win but the
# small 0.5*ATR target clips winners so it LOSES to plain buy&hold over the same entry windows + same horizon.
# This is a SCREENING pass (no promotion). Anything that beats B&H net 5bp routes to the prosecutor CI gate.
# Leakage-safe: entry at next hourly open (T+1), exits use only bars > entry, no forward peek beyond the held window.
# Disposable; re-run if cache refreshes. Reads parquet directly (offline).
import os, sys, glob
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import indicators as IND

CACHE = os.path.join(HERE, '.cache')
SPY_PQ_DIR = '/Users/caylanwilcox/code/Project-Genesis/ml_pipeline/data'
COST = 5e-4          # LIVE round-trip (swingLedger.ts) -- the bar we must beat net of
RSI_CUT = 30
ADX_CUT = 25
HORIZONS = [6, 12, 18, 24, 36]
H_BENCH = 12         # the prosecutor's benchmark horizon
RNG = np.random.default_rng(20260617)
TICKERS = ['SPY','QQQ','IWM']

# ---------------- DATA ----------------
def load_minute(tk):
    parts = []
    if tk == 'SPY':
        for yr in range(2020, 2025):
            fp = f"{SPY_PQ_DIR}/SPY_{yr}_1min.parquet"
            if os.path.exists(fp):
                d = pd.read_parquet(fp).rename(columns={'open':'Open','high':'High','low':'Low','close':'Close','volume':'Volume'})
                d = d.set_index('timestamp')[['Open','High','Low','Close','Volume']]
                parts.append(d)
    for f in sorted(glob.glob(os.path.join(CACHE, f'min_{tk}_*.parquet'))):
        parts.append(pd.read_parquet(f)[['Open','High','Low','Close','Volume']])
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep='first')]
    return df

def to_hourly_rth(mdf):
    rth = mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) &
              (mdf.index.time <  pd.Timestamp('16:00').time())]
    agg = rth.resample('1h').agg({'Open':'first','High':'max','Low':'min','Close':'last','Volume':'sum'}).dropna()
    agg = agg[(agg.index.time >= pd.Timestamp('09:30').time()) &
              (agg.index.time <  pd.Timestamp('16:00').time())]
    return agg

# ---------------- EXIT ENGINES (all return NET return per trade @ COST; entry = open[t+1]) ----------------
# Conventions: signal closes at bar t. Entry fills at open[t+1]. We simulate bars t+1 .. t+H.
# Pessimistic touch ordering: within a bar, if stop is touched we assume stop fills before target
# (matches the original label_forward_idx). Gap-through fills at the open.

def exit_hold(o,h,l,c,atr,t,H,n):
    """Hold to horizon: exit at close of bar t+H (or last available)."""
    last=min(t+H,n-1)
    if t+1>last: return None
    entry=o[t+1]; exit_px=c[last]
    return (exit_px-entry)/entry - COST

def exit_bracket(o,h,l,c,atr,t,H,n,tp_atr,sl_atr):
    """Symmetric/wide bracket: first of target / stop / time-at-horizon-close."""
    last=min(t+H,n-1)
    if t+1>last or np.isnan(atr[t]): return None
    entry=o[t+1]; tgt=entry+tp_atr*atr[t]; stp=entry-sl_atr*atr[t]
    exit_px=None
    for j in range(t+1,last+1):
        if o[j]<=stp: exit_px=o[j]; break        # gap through stop -> fill at open
        if l[j]<=stp and h[j]>=tgt: exit_px=stp; break   # both touched -> assume stop (pessimistic)
        if l[j]<=stp: exit_px=stp; break
        if o[j]>=tgt: exit_px=o[j]; break         # gap through target -> fill at open
        if h[j]>=tgt: exit_px=tgt; break
    if exit_px is None: exit_px=c[last]
    return (exit_px-entry)/entry - COST

def exit_trail(o,h,l,c,atr,t,H,n,k):
    """Chandelier-style ATR trailing stop at k*ATR below the running high. ATR fixed at entry (atr[t]).
    Exit when low breaches the trail; else exit at horizon close."""
    last=min(t+H,n-1)
    if t+1>last or np.isnan(atr[t]): return None
    entry=o[t+1]; a=atr[t]
    run_high=entry; exit_px=None
    for j in range(t+1,last+1):
        run_high=max(run_high, h[j])
        trail=run_high - k*a
        if o[j]<=trail: exit_px=o[j]; break       # gap below trail -> open
        if l[j]<=trail: exit_px=trail; break
    if exit_px is None: exit_px=c[last]
    return (exit_px-entry)/entry - COST

def exit_catastrophe(o,h,l,c,atr,t,H,n,cat_atr):
    """Hold to horizon, exit early ONLY on a large adverse move (-cat_atr*ATR), else ride to horizon close."""
    last=min(t+H,n-1)
    if t+1>last or np.isnan(atr[t]): return None
    entry=o[t+1]; stp=entry-cat_atr*atr[t]
    exit_px=None
    for j in range(t+1,last+1):
        if o[j]<=stp: exit_px=o[j]; break
        if l[j]<=stp: exit_px=stp; break
    if exit_px is None: exit_px=c[last]
    return (exit_px-entry)/entry - COST

def buyhold_net(o,c,t,H,n):
    """B&H benchmark: buy at open[t+1], hold exactly H bars, exit at close[t+H], net of COST."""
    last=min(t+H,n-1)
    if t+1>last: return None
    entry=o[t+1]; exit_px=c[last]
    return (exit_px-entry)/entry - COST

# ---------------- helpers ----------------
def winrate(x): x=np.asarray(x); return np.mean(x>0) if len(x) else np.nan
def expc(x): x=np.asarray(x); return np.mean(x) if len(x) else np.nan
def total(x): x=np.asarray(x); return np.sum(x) if len(x) else np.nan

# ---------------- build per-ticker series + entry signals ----------------
DATA={}
for tk in TICKERS:
    h=to_hourly_rth(load_minute(tk))
    ind=IND.compute(h)
    o=h['Open'].values; hi=h['High'].values; lo=h['Low'].values; cl=h['Close'].values
    atr=IND.atr(h,14).values
    rsi=ind['rsi14'].values; adx=ind['adx'].values
    n=len(h)
    DATA[tk]=dict(h=h,o=o,hi=hi,lo=lo,cl=cl,atr=atr,rsi=rsi,adx=adx,n=n,
                  day=pd.to_datetime(h.index).normalize().values.astype('datetime64[D]').astype(np.int64))
    print(f"{tk}: {n} hourly RTH bars {h.index.min()}..{h.index.max()}")

def entry_idx(tk, use_adx):
    D=DATA[tk]; n=D['n']
    base=(D['rsi']<RSI_CUT)
    if use_adx: base=base&(D['adx']>ADX_CUT)
    base=base & ~np.isnan(D['atr'])
    # need at least 1 bar after entry
    idx=np.where(base)[0]
    idx=idx[idx+1<n]
    return idx

# run one exit spec across an entry set, return arrays of net returns + day keys (ticker-offset for clustering)
def run_exit(tk_list, use_adx, fn, **kw):
    nets=[]; days=[]; H=kw.pop('H')
    for ti,tk in enumerate(tk_list):
        D=DATA[tk]; idx=entry_idx(tk,use_adx)
        for t in idx:
            r=fn(D['o'],D['hi'],D['lo'],D['cl'],D['atr'],t,H,D['n'],**kw)
            if r is None or np.isnan(r): continue
            nets.append(r); days.append(D['day'][t]+ti*10**7)
    return np.array(nets), np.array(days)

def run_bh(tk_list, use_adx, H):
    nets=[]; days=[]
    for ti,tk in enumerate(tk_list):
        D=DATA[tk]; idx=entry_idx(tk,use_adx)
        for t in idx:
            r=buyhold_net(D['o'],D['cl'],t,H,D['n'])
            if r is None or np.isnan(r): continue
            nets.append(r); days.append(D['day'][t]+ti*10**7)
    return np.array(nets), np.array(days)

# ---------------- REPORT ----------------
def line(label, net, bh):
    """net,bh aligned per-trade (same entries). Show candidate vs B&H + diff."""
    d=net-bh
    print(f"  {label:34s} n={len(net):4d}  exp/trade={expc(net)*100:+.4f}%  win={winrate(net):5.1%}  "
          f"total={total(net)*100:+7.2f}%  | B&H exp={expc(bh)*100:+.4f}%  "
          f"DIFF(exp)={expc(d)*100:+.4f}%  {'BEATS B&H' if expc(d)>0 else 'loses to B&H'}")
    return expc(d)

# Because every exit family shares the SAME entry set for a given (tk_list,use_adx),
# we align candidate vs B&H per-trade by recomputing both over the identical idx order.
def aligned(tk_list, use_adx, fn, H, **kw):
    cand=[]; bh=[]
    for tk in tk_list:
        D=DATA[tk]; idx=entry_idx(tk,use_adx)
        for t in idx:
            rc=fn(D['o'],D['hi'],D['lo'],D['cl'],D['atr'],t,H,D['n'],**kw)
            rb=buyhold_net(D['o'],D['cl'],t,H,D['n'])
            if rc is None or rb is None or np.isnan(rc) or np.isnan(rb): continue
            cand.append(rc); bh.append(rb)
    return np.array(cand), np.array(bh)

print("\n"+"="*108)
print("SALVAGE SCREEN: RSI14(hourly)<30 LONG entry, buy next hourly open. ALL net of 5bp. B&H = hold-to-close@horizon.")
print("="*108)

for use_adx in [False, True]:
    tag = "rsi<30 ALONE (ADX dropped)" if not use_adx else "rsi<30 & adx>25 (ADX gate ON)"
    for scope, tk_list in [("SPY", ['SPY']), ("POOLED 3", TICKERS)]:
        print(f"\n----- ENTRY: {tag}  |  SCOPE: {scope} -----")
        # B&H reference at H_BENCH for context
        bh_b, _ = run_bh(tk_list, use_adx, H_BENCH)
        print(f"  [benchmark] BUY&HOLD H={H_BENCH}: n={len(bh_b)} exp/trade={expc(bh_b)*100:+.4f}% "
              f"win={winrate(bh_b):.1%} total={total(bh_b)*100:+.2f}%")

        print("  -- (0) OLD BRACKET (the killed exit) tp0.5/sl2.0/H12 --")
        c,b=aligned(tk_list,use_adx,exit_bracket,12,tp_atr=0.5,sl_atr=2.0); line("OLD bracket tp0.5/sl2.0/H12",c,b)

        print("  -- (1) HOLD-TO-HORIZON sweep H --")
        for H in HORIZONS:
            c,b=aligned(tk_list,use_adx,exit_hold,H); line(f"hold-to-close H={H}",c,b)

        print("  -- (2) WIDE/SYMMETRIC BRACKET (H=12) --")
        for tp,sl in [(1.5,1.5),(2.0,2.0),(3.0,3.0),(2.0,1.5),(3.0,2.0),(1.5,3.0)]:
            c,b=aligned(tk_list,use_adx,exit_bracket,12,tp_atr=tp,sl_atr=sl); line(f"bracket tp{tp}/sl{sl}/H12",c,b)

        print("  -- (3) CHANDELIER TRAILING STOP (H=12, ATR@entry) --")
        for k in [1.5,2.5,3.5]:
            c,b=aligned(tk_list,use_adx,exit_trail,12,k=k); line(f"trail k={k}/H12",c,b)

        print("  -- (4) CATASTROPHE-STOP-ONLY (hold to H=12, early only on big adverse) --")
        for cat in [2.5,3.0,4.0]:
            c,b=aligned(tk_list,use_adx,exit_catastrophe,12,cat_atr=cat); line(f"catastrophe -{cat}ATR /H12",c,b)

# ---------------- day-block bootstrap CI for the most promising (hold-to-horizon) vs B&H ----------------
def boot_diff_ci(cand_days, cand, bh, reps=3000):
    """day-clustered paired bootstrap of mean(cand-bh). cand_days are ticker-offset day keys."""
    diff=cand-bh
    uniq=np.unique(cand_days); by={d:diff[cand_days==d] for d in uniq}
    out=np.empty(reps)
    for r in range(reps):
        pick=RNG.choice(uniq,len(uniq),True)
        out[r]=np.mean(np.concatenate([by[d] for d in pick]))
    return np.percentile(out,2.5), np.percentile(out,97.5)

def aligned_with_days(tk_list, use_adx, fn, H, **kw):
    cand=[]; bh=[]; days=[]
    for ti,tk in enumerate(tk_list):
        D=DATA[tk]; idx=entry_idx(tk,use_adx)
        for t in idx:
            rc=fn(D['o'],D['hi'],D['lo'],D['cl'],D['atr'],t,H,D['n'],**kw)
            rb=buyhold_net(D['o'],D['cl'],t,H,D['n'])
            if rc is None or rb is None or np.isnan(rc) or np.isnan(rb): continue
            cand.append(rc); bh.append(rb); days.append(D['day'][t]+ti*10**7)
    return np.array(cand),np.array(bh),np.array(days)

print("\n"+"="*108)
print("PAIRED DAY-BLOCK BOOTSTRAP 95% CI of (candidate - B&H) exp/trade for HOLD-TO-HORIZON candidates (ADX dropped)")
print("="*108)
for scope, tk_list in [("SPY", ['SPY']), ("POOLED 3", TICKERS)]:
    print(f"  --- {scope} ---")
    for H in HORIZONS:
        c,b,dy=aligned_with_days(tk_list,False,exit_hold,H)
        lo,hi=boot_diff_ci(dy,c,b)
        md=expc(c-b)
        verdict = "BEATS B&H (CI>0)" if lo>0 else ("LOSES (CI<0)" if hi<0 else "INDISTINGUISHABLE (CI spans 0)")
        print(f"    hold H={H:2d}: diff exp/trade={md*100:+.4f}%  CI[{lo*100:+.4f}%,{hi*100:+.4f}%]  -> {verdict}")

print("\nDONE.")

# ============================================================================================================
# PROSECUTE the only apparent winner: bracket tp1.5/sl3.0/H12 (tight target, very wide stop).
# Paired day-block bootstrap CI of (candidate - B&H) + per-year stability. This rule structurally trades
# many small clipped wins for rare big losses, so the point estimate can be a mirage -- test it hard.
# ============================================================================================================
print("\n"+"="*108)
print("PROSECUTION: bracket tp1.5/sl3.0/H12 vs B&H  (paired day-block CI, 3000 reps) + per-year DIFF stability")
print("="*108)
def aligned_full(tk_list, use_adx, fn, H, **kw):
    cand=[]; bh=[]; days=[]; yrs=[]
    for ti,tk in enumerate(tk_list):
        D=DATA[tk]; idx=entry_idx(tk,use_adx); yarr=pd.to_datetime(D['h'].index).year.values
        for t in idx:
            rc=fn(D['o'],D['hi'],D['lo'],D['cl'],D['atr'],t,H,D['n'],**kw)
            rb=buyhold_net(D['o'],D['cl'],t,H,D['n'])
            if rc is None or rb is None or np.isnan(rc) or np.isnan(rb): continue
            cand.append(rc); bh.append(rb); days.append(D['day'][t]+ti*10**7); yrs.append(yarr[t])
    return np.array(cand),np.array(bh),np.array(days),np.array(yrs)

for use_adx in [False, True]:
    tag="ADX dropped" if not use_adx else "ADX gate ON"
    for scope, tk_list in [("SPY", ['SPY']), ("POOLED 3", TICKERS)]:
        c,b,dy,yr=aligned_full(tk_list,use_adx,exit_bracket,12,tp_atr=1.5,sl_atr=3.0)
        lo,hi=boot_diff_ci(dy,c,b)
        md=expc(c-b)
        verdict="BEATS B&H (CI>0)" if lo>0 else ("LOSES (CI<0)" if hi<0 else "INDISTINGUISHABLE (CI spans 0)")
        print(f"  [{tag}] {scope}: n={len(c)} cand_exp={expc(c)*100:+.4f}% bh_exp={expc(b)*100:+.4f}% "
              f"DIFF={md*100:+.4f}% CI[{lo*100:+.4f}%,{hi*100:+.4f}%] -> {verdict}")
        # per-year diff
        py=[]
        for y in sorted(np.unique(yr)):
            m=yr==y
            py.append(f"{y}:{expc(c[m]-b[m])*100:+.3f}%(n{int(m.sum())})")
        print(f"           per-year DIFF: {'  '.join(py)}")
        npos=sum(1 for y in np.unique(yr) if expc(c[yr==y]-b[yr==y])>0)
        print(f"           years DIFF>0: {npos}/{len(np.unique(yr))}")

print("\nDONE-PROSECUTION.")
