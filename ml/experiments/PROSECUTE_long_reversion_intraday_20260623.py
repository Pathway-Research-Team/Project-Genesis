# [edge-prosecutor 2026-06-23] KILL: INTRADAY long-reversion (T1 oversold / T2 multi-day-drop / T3 gap-down-reclaim) on SPY/QQQ/IWM — 0/13 cells.
# Reason: gap-down-reclaim is a price-chasing TAX (paired vs be-long-the-day CI [-0.45,-1.84]%, decisively negative); best dollar cell dies day-block CI-lo<=0, drop-best-yr, Reality-Check p=0.571.
# Revisit: stable — do not re-test intraday price-action reversion on the triplet; re-open only with NEW data (options-implied move/skew, breadth, order flow) conditioning the bounce.
"""[edge-prosecutor 2026-06-23] KILL-or-KEEP gate on INTRADAY LONG-REVERSION triggers (SPY/QQQ/IWM).
Throwaway falsification script. Reads ONLY cached minute parquet (.cache); imports nothing from serving/training;
trains/promotes nothing. Underlying-only dollars (5bp); options are a downstream amplifier, not a rescue.

Triggers prosecuted:
  T1  Oversold: intraday RSI(14,5m)<30 OR price <= 2sigma below intraday rolling-VWAP-proxy -> long. (mostly prior-killed; confirm)
  T2  Multi-day drop then intraday up-reversal: prior 2-5 session cumret <= thr, then first 5m up-bar -> long.
  T3a Gap-down >= X% then RECLAIM prior CLOSE (5m close crosses back above prior close) -> long.  [PRIORITY / NEW]
  T3b Gap-down >= X% then RECLAIM OPENING-RANGE HIGH (first 15m hi) -> long.                       [PRIORITY / NEW]

HONEST ENTRY (binding): signal confirmed on 5m bar i (its close); ENTRY = open of bar i+1. No bar is both.
Exits: EOD close (intraday mission) AND next-session open (overnight cross-check). Cost 5bp RT.
Gate: exp>0 net & day-block CI-lo>0 & random-same-count null p<.05 & paired-vs-EOD CI excl 0 & drop-best-yr ok
      & survives White's Reality Check across the family. Any fail => KILL.
"""
import os, sys, glob
import numpy as np, pandas as pd

CACHE='/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache'
CORE=['SPY','QQQ','IWM']
COST=5e-4
RNG=np.random.default_rng(20260623)
OR_END=pd.Timestamp('09:45').time()          # opening range = 09:30-09:45
LAST_ENTRY=pd.Timestamp('15:30').time()

def load_min(tk):
    f=f'{CACHE}/min_{tk}_2019-06-01_2026-06-10.parquet'
    if os.path.exists(f):
        m=pd.read_parquet(f)
    else:
        fs=sorted(glob.glob(f'{CACHE}/min_{tk}_*.parquet'))
        m=pd.concat([pd.read_parquet(x) for x in fs])
    return m[~m.index.duplicated(keep='first')].sort_index()

def rth5(m):
    rth=m[(m.index.time>=pd.Timestamp('09:30').time())&(m.index.time<pd.Timestamp('16:00').time())]
    a=rth.resample('5min').agg({'Open':'first','High':'max','Low':'min','Close':'last','Volume':'sum'}).dropna()
    return a[(a.index.time>=pd.Timestamp('09:30').time())&(a.index.time<pd.Timestamp('16:00').time())]

def prior_reg_close(m):
    """point-in-time prior REGULAR-session 16:00 close per calendar day (available at next 09:30 open)."""
    rth=m[(m.index.time>=pd.Timestamp('09:30').time())&(m.index.time<pd.Timestamp('16:00').time())]
    by=rth.groupby(rth.index.normalize())['Close'].last()
    return by  # indexed by day -> that day's reg close

def daygroups(df):
    keys=pd.to_datetime(df.index).normalize()
    for k,idx in sorted(df.groupby(keys).groups.items(),key=lambda kv:kv[0]):
        yield k, df.loc[idx].sort_index()

def rsi(arr,n=14):
    d=np.diff(arr,prepend=arr[0]); up=np.clip(d,0,None); dn=np.clip(-d,0,None)
    ru=pd.Series(up).ewm(alpha=1/n,adjust=False).mean().values
    rd=pd.Series(dn).ewm(alpha=1/n,adjust=False).mean().values
    rs=np.divide(ru,rd,out=np.ones_like(ru),where=rd>0); return 100-100/(1+rs)

# ---- stats ----
def expc(x): return float(np.mean(x)) if len(x) else np.nan
def winrate(x): return float(np.mean(np.asarray(x)>0)) if len(x) else np.nan
def maxdd(net):
    eq=np.cumprod(1+net); pk=np.maximum.accumulate(eq); return float(((eq-pk)/pk).min()) if len(net) else np.nan
def block_boot(net,days,reps=1000):
    uniq=np.unique(days); by={d:net[days==d] for d in uniq}; out=np.empty(reps)
    for r in range(reps):
        pick=RNG.choice(uniq,size=len(uniq),replace=True); out[r]=np.concatenate([by[d] for d in pick]).mean()
    return out
def block_boot_paired(diff,days,reps=1000):
    uniq=np.unique(days); by={d:diff[days==d] for d in uniq}; out=np.empty(reps)
    for r in range(reps):
        pick=RNG.choice(uniq,size=len(uniq),replace=True); out[r]=np.concatenate([by[d] for d in pick]).mean()
    return out

# ---- signal builders: each returns list of dicts {date,dir,entry,eod,nopen,year, eod_ret_paired} ----
def build_pool_long(bars):
    """every bar (to cutoff) as a long-to-EOD entry -> random/hold-to-EOD pool, net cost."""
    out=[]
    for k,d in daygroups(bars):
        O=d['Open'].values; C=d['Close'].values; eod=C[-1]; tt=d.index.time
        for i in range(len(d)-1):
            if tt[i]>LAST_ENTRY: break
            e=O[i+1]
            if e>0: out.append((eod-e)/e-COST)
    return np.array(out)

def gap_reclaim_trades(bars, pclose, gap_thr, reclaim='close'):
    """T3: gap-down<=gap_thr (neg), then 5m close reclaims prior-close (or OR-high). entry=next 5m open."""
    days=list(daygroups(bars))
    nopen={days[i][0]: days[i+1][1]['Open'].values[0] for i in range(len(days)-1)}
    out=[]
    for k,d in days:
        if k not in pclose.index: continue
        pc=pclose.loc[k] if k in pclose.index else np.nan
        # prior reg close = the value indexed at PREVIOUS day; pclose is day->that day's close
        # we need yesterday's close: shift
        # build via integer position below instead
        pass
    # build prior-close map: yesterday's reg close
    pc_by_day={}
    pcv=pclose
    didx=list(pcv.index)
    for i in range(1,len(didx)):
        pc_by_day[didx[i]]=pcv.iloc[i-1]
    for k,d in days:
        if k not in pc_by_day: continue
        pc=pc_by_day[k]
        O=d['Open'].values; H=d['High'].values; C=d['Close'].values; tt=d.index.time
        op=O[0]
        gap=(op-pc)/pc
        if gap> gap_thr:   # gap_thr negative; require gap <= thr (deep enough gap DOWN)
            continue
        # opening range high (09:30-09:45)
        ormask=[t<OR_END for t in tt]
        orhi=H[np.array(ormask)].max() if any(ormask) else H[0]
        lvl = pc if reclaim=='close' else orhi
        sig=None
        for i in range(len(d)-1):
            if tt[i]<OR_END and reclaim=='orhigh':   # OR not formed yet
                continue
            if C[i] > lvl and tt[i]<=LAST_ENTRY:
                sig=i; break
        if sig is None or sig+1>=len(d): continue
        entry=O[sig+1]; eod=C[-1]
        if entry<=0: continue
        net_cl=(eod-entry)/entry-COST
        # paired hold-to-EOD baseline = long from SAME entry bar to EOD (identical here) -> use buy@open(0)->EOD as B&H paired
        bh=(eod-op)/op-COST   # buy at today's open hold to close (the "just be long today" baseline)
        rec=dict(date=k,dir=1,year=pd.Timestamp(k).year,net_cl=net_cl,paired_bh=net_cl-bh,gap=gap)
        if k in nopen: rec['net_on']=(nopen[k]-entry)/entry-COST
        out.append(rec)
    return out

def multiday_drop_trades(bars, dclose_series, lookback, drop_thr):
    """T2: prior `lookback` reg-session cumret <= drop_thr (neg), then first 5m UP bar (C>O) -> long next open."""
    days=list(daygroups(bars))
    nopen={days[i][0]: days[i+1][1]['Open'].values[0] for i in range(len(days)-1)}
    dser=dclose_series  # day->reg close
    didx=list(dser.index)
    pos={d:i for i,d in enumerate(didx)}
    out=[]
    for k,d in days:
        if k not in pos: continue
        i0=pos[k]
        if i0-lookback<0: continue
        cumret=(dser.iloc[i0-1]-dser.iloc[i0-1-lookback])/dser.iloc[i0-1-lookback]  # prior `lookback` days, ending YESTERDAY
        if cumret> drop_thr: continue
        O=d['Open'].values; C=d['Close'].values; tt=d.index.time; op=O[0]; eod=C[-1]
        sig=None
        for i in range(len(d)-1):
            if tt[i]>LAST_ENTRY: break
            if C[i]>O[i]:   # first up bar
                sig=i; break
        if sig is None or sig+1>=len(d): continue
        entry=O[sig+1]
        if entry<=0: continue
        net_cl=(eod-entry)/entry-COST; bh=(eod-op)/op-COST
        rec=dict(date=k,dir=1,year=pd.Timestamp(k).year,net_cl=net_cl,paired_bh=net_cl-bh)
        if k in nopen: rec['net_on']=(nopen[k]-entry)/entry-COST
        out.append(rec)
    return out

def oversold_trades(bars):
    """T1: 5m RSI(14)<30 -> long next open. (Prior-killed family; confirm.)"""
    days=list(daygroups(bars))
    nopen={days[i][0]: days[i+1][1]['Open'].values[0] for i in range(len(days)-1)}
    out=[]
    for k,d in days:
        O=d['Open'].values; C=d['Close'].values; tt=d.index.time; op=O[0]; eod=C[-1]
        r=rsi(C,14); sig=None
        for i in range(2,len(d)-1):
            if tt[i]>LAST_ENTRY: break
            if r[i]<30: sig=i; break
        if sig is None or sig+1>=len(d): continue
        entry=O[sig+1]
        if entry<=0: continue
        net_cl=(eod-entry)/entry-COST; bh=(eod-op)/op-COST
        rec=dict(date=k,dir=1,year=pd.Timestamp(k).year,net_cl=net_cl,paired_bh=net_cl-bh)
        if k in nopen: rec['net_on']=(nopen[k]-entry)/entry-COST
        out.append(rec)
    return out

# ---- adjudication ----
def adjudicate(name, recs, key, pool):
    sub=[t for t in recs if key in t]
    if len(sub)<40:
        return dict(strat=name,n=len(sub),_short=True,why='underpowered n<40')
    net=np.array([t[key] for t in sub])
    days=np.array([np.datetime64(pd.Timestamp(t['date']),'D').astype('int64') for t in sub])
    years=np.array([t['year'] for t in sub])
    exp=expc(net); wr=winrate(net)
    boot=block_boot(net,days,reps=1000); lo,hi=np.percentile(boot,[2.5,97.5])
    nulls=np.array([pool[RNG.integers(0,len(pool),len(net))].mean() for _ in range(2000)])
    p_null=float((nulls>=exp).mean())
    # paired vs buy-at-open-hold-to-close (only for CLOSE key)
    pci=None
    if key=='net_cl':
        diff=np.array([t['paired_bh'] for t in sub])
        pb=block_boot_paired(diff,days,reps=1000); pci=(float(np.percentile(pb,2.5)),float(np.percentile(pb,97.5)),float(diff.mean()))
    yr={int(y):expc(net[years==y]) for y in np.unique(years) if (years==y).sum()>=5}
    by=max(yr,key=yr.get) if yr else None
    nb=net[years!=by] if by is not None else net
    year_ok=(expc(nb)>0) if len(nb) else False
    return dict(strat=name,n=len(net),win=wr,exp=exp,ci_lo=lo,ci_hi=hi,p_null=p_null,
                dd=maxdd(net),year_ok=year_ok,paired=pci,_short=False,boot=boot,years=yr)

def main():
    print("Loading minute bars (cached parquet only)...",flush=True)
    M={tk:load_min(tk) for tk in CORE}
    bars={tk:rth5(M[tk]) for tk in CORE}
    rclose={tk:prior_reg_close(M[tk]) for tk in CORE}
    pool={tk:build_pool_long(bars[tk]) for tk in CORE}
    pool_all=np.concatenate(list(pool.values()))

    GAPS=[-0.003,-0.005,-0.010]
    fam=[]   # (label, recs_pooled)
    # T3a/b gap reclaim
    for thr in GAPS:
        for rc,lab in [('close','T3a-GapReclaimPC'),('orhigh','T3b-GapReclaimORH')]:
            pooled=[]
            for tk in CORE:
                pooled+=gap_reclaim_trades(bars[tk],rclose[tk],thr,reclaim=rc)
            fam.append((f"{lab}@{int(thr*1000)}bp",pooled))
    # T2 multi-day drop
    for lb in [2,3,5]:
        for dthr in [-0.02,-0.03]:
            pooled=[]
            for tk in CORE:
                pooled+=multiday_drop_trades(bars[tk],rclose[tk],lb,dthr)
            fam.append((f"T2-Drop{lb}d@{int(dthr*100)}pct",pooled))
    # T1 oversold (confirm)
    pooled=[]
    for tk in CORE: pooled+=oversold_trades(bars[tk])
    fam.append(("T1-RSI<30",pooled))

    print("\n"+"="*132)
    print(f"{'STRATEGY':<26}{'exit':<8}{'n':>6}{'win':>6}{'exp/t':>9}{'ci_lo':>9}{'ci_hi':>9}{'nullP':>7}"
          f"{'pairCI(lo,hi)':>20}{'maxDD':>8}{'yr':>4}  VERDICT")
    print("="*132)
    boot_store={}; results=[]
    for lab,recs in fam:
        for key,ex in [('net_cl','CLOSE'),('net_on','O/NIGHT')]:
            r=adjudicate(lab,recs,key,pool_all)
            if r.get('_short'):
                print(f"{lab:<26}{ex:<8}{r['n']:>6}  -> {r['why']}"); continue
            # gate
            if r['exp']<=0: g,why='KILL','exp<=0'
            elif r['ci_lo']<=0: g,why='KILL','dayblock CI-lo<=0'
            elif r['p_null']>0.05: g,why='KILL',f"null p={r['p_null']:.3f}"
            elif r['paired'] is not None and r['paired'][0]<=0: g,why='KILL','paired-vs-B&H CI incl 0'
            elif not r['year_ok']: g,why='KILL','dies w/o best yr'
            else: g,why='SURVIVE-CORE','passed core'
            pc=r['paired']; pcs=f"[{pc[0]*100:+.2f},{pc[1]*100:+.2f}]" if pc else "   --   "
            print(f"{lab:<26}{ex:<8}{r['n']:>6}{r['win']:>6.0%}{r['exp']*100:>+8.3f}%{r['ci_lo']*100:>+8.3f}%"
                  f"{r['ci_hi']*100:>+8.3f}%{r['p_null']:>7.3f}{pcs:>20}{r['dd']*100:>+7.1f}%{str(r['year_ok'])[:1]:>4}  {g}: {why}")
            if ex=='CLOSE':
                boot_store[lab]=r['boot']; results.append((lab,g,r))
    # White's Reality Check across the CLOSE family (best-of-N deflation)
    print("\n--- White's Reality Check (best-of-family deflation, CLOSE exits, 2000 reps) ---")
    labs=list(boot_store.keys())
    if labs:
        # center each strat's bootstrap dist (boot - mean) -> max over family null
        obs_max=max(np.mean(boot_store[l]) for l in labs)
        argbest=max(labs,key=lambda l:np.mean(boot_store[l]))
        cent={l:boot_store[l]-np.mean(boot_store[l]) for l in labs}
        reps=len(next(iter(cent.values())))
        nullmax=np.maximum.reduce([cent[l] for l in labs])
        p_rc=float((nullmax>=obs_max).mean())
        print(f"  best strat: {argbest}  obs best exp/t={obs_max*100:+.3f}%   Reality-Check p={p_rc:.3f}  (family size={len(labs)})")
        print(f"  Bonferroni alpha for family of {len(labs)} = {0.05/len(labs):.4f}")
    print("\nDONE.")

if __name__=='__main__':
    main()
