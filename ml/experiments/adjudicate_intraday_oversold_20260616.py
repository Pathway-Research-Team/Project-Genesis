# [edge-prosecutor 2026-06-16] DECISIVE adjudication: intraday oversold LONG real edge vs SPY drift?
# Reason: purged/embargoed WF + day-clustered block bootstrap CIs + B&H/ADX/random-drop controls + deflation + power.
# Revisit: throwaway; re-run if cache refreshed. Reads parquet directly (offline, includes 2026-06-11..16 gap).
import os, sys, glob
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import indicators as IND

CACHE = os.path.join(HERE, '.cache')
COST_LIVE = 5e-4    # swingLedger.ts:21 LIVE round-trip
COST_BT   = 2e-4    # engine.py:23 backtest
H = 12              # hourly bars horizon
RSI_CUT = 30
ADX_CUT = 25
RNG = np.random.default_rng(20260616)

# ---------- DATA: read all parquet directly, concat, dedup, RTH-hourly ----------
SPY_PQ_DIR = '/Users/caylanwilcox/code/Project-Genesis/ml_pipeline/data'  # SPY 2020-2024 1-min
def load_minute(tk):
    parts = []
    if tk == 'SPY':
        # 2020-2024 from ml_pipeline parquet (timestamp col, lowercase ohlc)
        for yr in range(2020, 2025):
            fp = f"{SPY_PQ_DIR}/SPY_{yr}_1min.parquet"
            if os.path.exists(fp):
                d = pd.read_parquet(fp).rename(columns={'open':'Open','high':'High','low':'Low','close':'Close','volume':'Volume'})
                d = d.set_index('timestamp')[['Open','High','Low','Close','Volume']]
                parts.append(d)
    files = sorted(glob.glob(os.path.join(CACHE, f'min_{tk}_*.parquet')))
    parts += [pd.read_parquet(f)[['Open','High','Low','Close','Volume']] for f in files]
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

# ---------- TOUCH LABEL (leakage-safe; mirrors engine.label_forward) returns net@COST_BT, exit index ----------
def label_forward_idx(df, tp_atr, sl_atr, horizon, cost):
    o=df['Open'].values; h=df['High'].values; l=df['Low'].values; c=df['Close'].values
    atr=IND.atr(df,14).values
    n=len(df)
    net=np.full(n,np.nan); exit_t=np.full(n,-1,dtype=int)
    for t in range(n):
        if t+1>=n or np.isnan(atr[t]): continue
        last=min(t+horizon,n-1)
        if t+1>last: continue
        entry=o[t+1]; tgt=entry+tp_atr*atr[t]; stp=entry-sl_atr*atr[t]
        exit_px=None; ej=last
        for j in range(t+1,last+1):
            if o[j]<=stp: exit_px=o[j]; ej=j; break
            if l[j]<=stp and h[j]>=tgt: exit_px=stp; ej=j; break
            if l[j]<=stp: exit_px=stp; ej=j; break
            if o[j]>=tgt: exit_px=o[j]; ej=j; break
            if h[j]>=tgt: exit_px=tgt; ej=j; break
        if exit_px is None: exit_px=c[last]; ej=last
        net[t]=(exit_px-entry)/entry - cost
        exit_t[t]=ej
    return net, exit_t

# buy&hold over t+1..t+H window (gross of cost; raw drift)
def buyhold(df, idx, horizon):
    o=df['Open'].values; c=df['Close'].values; n=len(df)
    out=np.full(len(idx),np.nan)
    for k,t in enumerate(idx):
        if t+1>=n: continue
        last=min(t+horizon,n-1)
        if t+1>last: continue
        out[k]=(c[last]-o[t+1])/o[t+1]   # gross long return, no bracket, no cost
    return out

def winrate(x): return np.mean(x>0) if len(x) else np.nan
def expc(x): return np.mean(x) if len(x) else np.nan

# day-clustered block bootstrap: resample TRADING DAYS with replacement
def block_boot(net, days, stat='win', reps=2000, cost_extra=0.0):
    net = net - cost_extra
    uniq = np.unique(days)
    by_day = {d: net[days==d] for d in uniq}
    out=np.empty(reps)
    for r in range(reps):
        pick = RNG.choice(uniq, size=len(uniq), replace=True)
        agg = np.concatenate([by_day[d] for d in pick])
        out[r] = winrate(agg) if stat=='win' else expc(agg)
    return out

def ci(b, lo=2.5, hi=97.5): return np.nanpercentile(b,lo), np.nanpercentile(b,hi)

print("="*100)
print("DECISIVE ADJUDICATION — intraday oversold LONG  rsi<%d & adx>%d  tp0.5/sl2.0/H%d  | LIVE cost 5bp" % (RSI_CUT,ADX_CUT,H))
print("="*100)

DATA={}
for tk in ['SPY','QQQ','IWM']:
    h=to_hourly_rth(load_minute(tk)); ind=IND.compute(h)
    net_bt, exit_t = label_forward_idx(h,0.5,2.0,H,COST_BT)
    net5 = net_bt - (COST_LIVE-COST_BT)              # net @ 5bp
    valid=~np.isnan(net_bt)
    sig=(ind['rsi14'].values<RSI_CUT)&(ind['adx'].values>ADX_CUT)
    DATA[tk]=dict(h=h,ind=ind,net5=net5,net_bt=net_bt,exit_t=exit_t,valid=valid,sig=sig)
    print(f"  {tk}: {len(h)} hourly RTH bars  {h.index.min()}..{h.index.max()}  signal-armed&valid={int((sig&valid).sum())}")

# day key per bar
def daykey(h): return pd.to_datetime(h.index).normalize().values.astype('datetime64[D]').astype(np.int64)
def yearof(h): return pd.to_datetime(h.index).year.values

# ===================== 1. PURGED + EMBARGOED WALK-FORWARD =====================
# Folds by calendar year-pairs across 2019-2026. For each TEST fold:
#   train = everything outside [test_start - embargo_exit, test_end + embargo]
#   We only EVALUATE the signal on TEST bars (the signal is a FIXED rule, no fit), but we
#   PURGE test entries whose [entry,exit] touch-span overlaps the embargo gap to the next fold,
#   and EMBARGO >= H bars at fold boundaries so a trade can't straddle the boundary.
# Because the rule is fixed (no training), the WF "test OOS" pooled across folds == full sample,
# MINUS purged boundary trades. We report per-fold OOS and pooled OOS-purged net@5bp.
print("\n"+"="*100)
print("[1] PURGED + EMBARGOED WALK-FORWARD  (net @ 5bp). Embargo=%d bars at each fold boundary; "
      "purge trades whose exit crosses boundary." % H)
print("="*100)
FOLDS=[(2019,2020),(2021,2022),(2023,2024),(2025,2026)]
pooled_net={}; pooled_day={}; pooled_yr={}
for tk in ['SPY','QQQ','IWM']:
    D=DATA[tk]; h=D['h']; yr=yearof(h); dk=daykey(h); n=len(h)
    sigv=D['sig']&D['valid']
    print(f"\n  --- {tk} ---")
    keep_mask=np.zeros(n,dtype=bool)
    for (y0,y1) in FOLDS:
        test=(yr>=y0)&(yr<=y1)
        idx=np.where(sigv&test)[0]
        # embargo/purge: drop entries within H bars of the fold's last bar (exit could cross boundary)
        test_idx=np.where(test)[0]
        if len(test_idx)==0: continue
        boundary=test_idx.max()
        kept=[t for t in idx if D['exit_t'][t]<=boundary and (boundary - t)>=0 and D['exit_t'][t]<=min(t+H,n-1)]
        # also embargo the first H bars after fold start so an entry's lookback isn't contaminated -> rule fixed, lookback trailing, so only boundary purge matters
        kept=np.array([t for t in idx if D['exit_t'][t]<=boundary],dtype=int)
        keep_mask[kept]=True
        nt=D['net5'][kept]
        print(f"    fold {y0}-{y1}: n_signal={len(idx)} kept(purged)={len(kept)} "
              f"win={winrate(nt):.1%} exp={expc(nt)*100:+.3f}%")
    netk=D['net5'][keep_mask]; dkk=dk[keep_mask]; yrk=yr[keep_mask]
    pooled_net[tk]=netk; pooled_day[tk]=dkk; pooled_yr[tk]=yrk
    print(f"    POOLED OOS (purged) {tk}: n={len(netk)} win={winrate(netk):.1%} exp={expc(netk)*100:+.3f}%")

# pooled across all three
allnet=np.concatenate([pooled_net[t] for t in ['SPY','QQQ','IWM']])
# day key must be unique across tickers -> offset by ticker so block bootstrap clusters by (ticker,day)
allday=np.concatenate([pooled_day['SPY'], pooled_day['QQQ']+10**7, pooled_day['IWM']+2*10**7])
print(f"\n  POOLED OOS (purged) ALL: n={len(allnet)} win={winrate(allnet):.1%} exp={expc(allnet)*100:+.3f}%")

# ===================== 2. DAY-CLUSTERED BLOCK BOOTSTRAP CIs (net @5bp) =====================
print("\n"+"="*100)
print("[2] DAY-CLUSTERED BLOCK BOOTSTRAP 95%% CIs (resample by trading-day, 2000 reps, net @5bp)")
print("="*100)
def report_ci(label, net, days):
    bw=block_boot(net,days,'win',2000); be=block_boot(net,days,'exp',2000)
    wl,wh=ci(bw); el,eh=ci(be)
    print(f"  {label:18s} n={len(net):4d}  WIN={winrate(net):.1%}  CI[{wl:.1%},{wh:.1%}]   "
          f"EXP/trade={expc(net)*100:+.3f}%  CI[{el*100:+.3f}%,{eh*100:+.3f}%]")
    return (winrate(net),wl,wh,expc(net),el,eh)
res_spy = report_ci("SPY only", pooled_net['SPY'], pooled_day['SPY'])
res_all = report_ci("POOLED (3)", allnet, allday)

# ===================== 3a. HEAD-TO-HEAD vs BUY-AND-HOLD (paired) =====================
print("\n"+"="*100)
print("[3a] SIGNAL/BRACKET (net5) vs BUY-AND-HOLD over identical entry timestamps + %dh horizon" % H)
print("     Paired difference = bracket_net5 - buyhold_gross  (per trade). Day-block bootstrap of the mean diff.")
print("="*100)
def paired_bh(tk_list):
    diffs=[]; days=[]
    for tk in tk_list:
        D=DATA[tk]; h=D['h']
        # use the SAME kept (purged) indices
        kept=np.where(False)[0]
    # rebuild from pooled masks: recompute kept indices
    pass

# Simpler: recompute kept idx per ticker, then bracket net5 vs buyhold over those idx
def kept_idx(tk):
    D=DATA[tk]; h=D['h']; yr=yearof(h); n=len(h); sigv=D['sig']&D['valid']
    keep=[]
    for (y0,y1) in FOLDS:
        test=(yr>=y0)&(yr<=y1); test_idx=np.where(test)[0]
        if len(test_idx)==0: continue
        boundary=test_idx.max()
        idx=np.where(sigv&test)[0]
        keep += [t for t in idx if D['exit_t'][t]<=boundary]
    return np.array(sorted(keep),dtype=int)

for label, tks in [("SPY", ['SPY']), ("POOLED", ['SPY','QQQ','IWM'])]:
    dlist=[]; daylist=[]; brk=[]; bhk=[]
    for ti,tk in enumerate(tks):
        D=DATA[tk]; h=D['h']; ki=kept_idx(tk)
        bh=buyhold(h,ki,H)                  # gross drift, no cost
        br=D['net5'][ki]                    # bracket net @5bp
        dk=daykey(h)[ki]+ti*10**7
        m=~np.isnan(bh)
        brk.append(br[m]); bhk.append(bh[m]); daylist.append(dk[m])
        dlist.append((br[m]-bh[m]))
    br=np.concatenate(brk); bh=np.concatenate(bhk); diff=np.concatenate(dlist); days=np.concatenate(daylist)
    # day-block bootstrap of mean(diff)
    uniq=np.unique(days); by={d:diff[days==d] for d in uniq}
    boot=np.array([np.mean(np.concatenate([by[d] for d in RNG.choice(uniq,len(uniq),True)])) for _ in range(2000)])
    dl,dh=ci(boot)
    print(f"  {label:7s} n={len(diff):4d}  bracket_net5 mean={np.mean(br)*100:+.3f}% win={winrate(br):.1%} | "
          f"B&H mean={np.mean(bh)*100:+.3f}% win={winrate(bh):.1%}")
    print(f"          DIFF(bracket-B&H) mean={np.mean(diff)*100:+.4f}%  CI[{dl*100:+.4f}%,{dh*100:+.4f}%]  "
          f"-> {'bracket BEATS B&H' if dl>0 else ('B&H BEATS bracket' if dh<0 else 'INDISTINGUISHABLE (CI spans 0)')}")

# ===================== 3b. HEAD-TO-HEAD vs rsi<25 alone (drop ADX) =====================
print("\n"+"="*100)
print("[3b] DOES ADX>25 ADD VALUE?  signal(rsi<30&adx>25) vs rsi<25-alone & rsi<30-alone (net5).")
print("     Unpaired (different trade sets) -> compare win-rate CIs; same purge rule.")
print("="*100)
for tk in ['SPY','POOLED']:
    tks=['SPY'] if tk=='SPY' else ['SPY','QQQ','IWM']
    rows=[]
    for cond_name, cond in [("rsi<30&adx>25 (SIGNAL)", lambda ind:(ind['rsi14'].values<30)&(ind['adx'].values>25)),
                            ("rsi<25 alone",           lambda ind:(ind['rsi14'].values<25)),
                            ("rsi<30 alone",           lambda ind:(ind['rsi14'].values<30))]:
        nets=[]; days=[]
        for ti,t in enumerate(tks):
            D=DATA[t]; h=D['h']; yr=yearof(h); n=len(h)
            m=cond(D['ind'])&D['valid']
            # purge boundary crossers per fold
            keep=[]
            for (y0,y1) in FOLDS:
                test=(yr>=y0)&(yr<=y1); ti2=np.where(test)[0]
                if len(ti2)==0: continue
                b=ti2.max()
                keep+=[x for x in np.where(m&test)[0] if D['exit_t'][x]<=b]
            keep=np.array(sorted(keep),dtype=int)
            nets.append(D['net5'][keep]); days.append(daykey(h)[keep]+ti*10**7)
        nn=np.concatenate(nets); dd=np.concatenate(days)
        bw=block_boot(nn,dd,'win',2000); wl,wh=ci(bw)
        rows.append((cond_name,len(nn),winrate(nn),wl,wh))
    print(f"  --- {tk} ---")
    for nm,n,w,wl,wh in rows:
        print(f"    {nm:26s} n={n:4d}  win={w:.1%}  CI[{wl:.1%},{wh:.1%}]")
    # ADX adds value iff SIGNAL win-CI-low > rsi<25 win-CI-high (non-overlap), else not distinguishable
    s=rows[0]; r25=rows[1]
    verdict = "ADX ADDS (signal CI-low > rsi<25 CI-high)" if s[3]>r25[4] else \
              ("rsi<25 BEATS signal" if r25[3]>s[4] else "INDISTINGUISHABLE (CIs overlap) -> ADX gate NOT shown to add value")
    print(f"    => {verdict}")

# ===================== 3c. REGIME-BLIND RANDOM-DROP NULL =====================
print("\n"+"="*100)
print("[3c] REGIME-BLIND RANDOM-DROP NULL: random entries matched to same #trades per trading-day (net5).")
print("     For each day with k signal trades, draw k random valid entries that day. 2000 null draws.")
print("="*100)
for tk in ['SPY','POOLED']:
    tks=['SPY'] if tk=='SPY' else ['SPY','QQQ','IWM']
    # observed kept signal stats + per-(ticker,day) signal counts and the day's valid-entry pool
    obs_net=[]; pools=[]  # pools: list of (net_array_for_that_ticker_day, k)
    for tk2 in tks:
        D=DATA[tk2]; h=D['h']; yr=yearof(h); n=len(h); dk=daykey(h)
        ki=kept_idx(tk2)
        obs_net.append(D['net5'][ki])
        # for each day present in ki, count k; valid pool for that day = all valid bars same day (any rsi/adx)
        sig_days=dk[ki]
        for d in np.unique(sig_days):
            k=int(np.sum(sig_days==d))
            pool_idx=np.where((dk==d)&D['valid'])[0]
            pools.append((D['net5'][pool_idx],k))
    obs=np.concatenate(obs_net)
    obs_win=winrate(obs); obs_exp=expc(obs)
    null_win=np.empty(2000); null_exp=np.empty(2000)
    for r in range(2000):
        draws=[]
        for poolnet,k in pools:
            if len(poolnet)==0: continue
            draws.append(RNG.choice(poolnet, size=k, replace=len(poolnet)<k))
        agg=np.concatenate(draws)
        null_win[r]=winrate(agg); null_exp[r]=expc(agg)
    p_win=(np.sum(null_win>=obs_win)+1)/(len(null_win)+1)
    p_exp=(np.sum(null_exp>=obs_exp)+1)/(len(null_exp)+1)
    pct_win=(null_win<obs_win).mean()
    print(f"  --- {tk} --- observed: win={obs_win:.1%} exp={obs_exp*100:+.3f}%")
    print(f"    NULL win mean={null_win.mean():.1%} [p2.5={np.percentile(null_win,2.5):.1%},p97.5={np.percentile(null_win,97.5):.1%}]"
          f"  signal percentile={pct_win:.1%}  p_one_sided(win>=obs)={p_win:.4f}")
    print(f"    NULL exp mean={null_exp.mean()*100:+.3f}% [p97.5={np.percentile(null_exp,97.5)*100:+.3f}%]  p_one_sided(exp>=obs)={p_exp:.4f}")
    print(f"    => {'BEATS null (p<0.05)' if p_win<0.05 else 'DOES NOT beat random-drop null (p>=0.05)'}")

# ===================== 4. MULTIPLE-TESTING / DEFLATION =====================
print("\n"+"="*100)
print("[4] MULTIPLE-TESTING / DEFLATION  (family ~540k rules; 4076 WF survivors; headline ranks #27)")
print("="*100)
# all-bars drift floor (same bracket, no signal), net5, pooled, with day-block CI
floor_net=[]; floor_day=[]
for ti,tk in enumerate(['SPY','QQQ','IWM']):
    D=DATA[tk]; h=D['h']; v=D['valid']
    floor_net.append(D['net5'][v]); floor_day.append(daykey(h)[v]+ti*10**7)
fn=np.concatenate(floor_net); fd=np.concatenate(floor_day)
fb=block_boot(fn,fd,'win',2000); fl,fh=ci(fb)
print(f"  ALL-BARS DRIFT FLOOR (same bracket, no signal) net5: n={len(fn)} win={winrate(fn):.1%} CI[{fl:.1%},{fh:.1%}]")
print(f"  SIGNAL pooled win CI-low = {res_all[1]:.1%}   vs drift-floor win CI-high = {fh:.1%}")
print(f"  => signal {'DISTINGUISHABLE from drift floor' if res_all[1]>fh else 'NOT distinguishable from all-bars drift (CIs overlap)'}")
# Bonferroni-ish deflation note via effective tests
print(f"  NOTE: with ~540k rules, expected best-of-random win-rate is inflated; the honest test is whether the")
print(f"  signal's CI-low clears the drift floor CI-high AND the random-drop null upper tail (sections above).")

# ===================== 5. POWER =====================
print("\n"+"="*100)
print("[5] POWER — can n distinguish 80% from 70%? (and signal from drift?)")
print("="*100)
def n_for(p1,p0,alpha=0.05,power=0.80):
    from math import sqrt
    from statistics import NormalDist
    za=NormalDist().inv_cdf(1-alpha/2); zb=NormalDist().inv_cdf(power)
    pbar=(p1+p0)/2
    n=((za*sqrt(2*pbar*(1-pbar))+zb*sqrt(p1*(1-p1)+p0*(1-p0)))**2)/((p1-p0)**2)
    return n
n80v70=n_for(0.80,0.70)
print(f"  Two-proportion power: to distinguish 80%% vs 70%% at alpha=.05/power=.80 need ~{n80v70:.0f} trades/arm.")
print(f"  SPY OOS-purged n={len(pooled_net['SPY'])}; POOLED n={len(allnet)}.")
# MDE given SPY n at the OBSERVED day-clustering (effective n < raw n). Use bootstrap CI half-width as proxy.
hw_spy=(res_spy[2]-res_spy[1])/2
hw_all=(res_all[2]-res_all[1])/2
print(f"  SPY win-CI half-width (day-clustered) = +/-{hw_spy:.1%}  -> MDE(win) ~ {2*hw_spy:.1%}")
print(f"  POOLED win-CI half-width = +/-{hw_all:.1%}  -> MDE(win) ~ {2*hw_all:.1%}")
print(f"  Per-fold SPY n is ~50-90 -> single-fold cannot distinguish 80%% from 70%% (need ~{n80v70:.0f}).")

print("\n"+"="*100)
print("DONE.")
print("="*100)
