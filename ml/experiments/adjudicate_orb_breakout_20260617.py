# [edge-prosecutor 2026-06-17] DECISIVE adjudication: Opening-Range Breakout (ORB) intraday momentum — real edge or drift/noise?
# Reason: full gauntlet — expectancy net cost, vs B&H (paired day-block CI), vs random-entry null (2000 draws, p),
#         year-by-year, per-ticker, parameter neighborhood. Leakage-safe: entry only AFTER OR forms + AFTER trigger bar
#         closes, fill on NEXT-bar open, never peek forward. Hold to 16:00 close, no overnight.
# Revisit: throwaway; re-run if cache refreshed. Reads parquet directly (offline; includes 2026-06-11..16 gap).
# Engine is VECTORIZED per-day (numpy) so the 48-config neighborhood sweep is tractable.
import os, sys, glob, functools
import numpy as np, pandas as pd

def log(*a):
    print(*a, flush=True)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import indicators as IND

CACHE = os.path.join(HERE, '.cache')
SPY_PQ_DIR = '/Users/caylanwilcox/code/Project-Genesis/ml_pipeline/data'
RNG = np.random.default_rng(20260617)

COST_RT  = 5e-4
SLIP_1BP = 1e-4
TOTAL_FRICTION = COST_RT + SLIP_1BP

OR_MIN=30; BAR_MIN=5; NO_ENTRY_AFTER='14:00'; RTH_OPEN,RTH_CLOSE='09:30','16:00'

def load_minute(tk):
    parts=[]
    if tk=='SPY':
        for yr in range(2020,2025):
            fp=f"{SPY_PQ_DIR}/SPY_{yr}_1min.parquet"
            if os.path.exists(fp):
                d=pd.read_parquet(fp).rename(columns={'open':'Open','high':'High','low':'Low','close':'Close','volume':'Volume'})
                d=d.set_index('timestamp')[['Open','High','Low','Close','Volume']]; parts.append(d)
    files=sorted(glob.glob(os.path.join(CACHE,f'min_{tk}_*.parquet')))
    parts+=[pd.read_parquet(f)[['Open','High','Low','Close','Volume']] for f in files]
    df=pd.concat(parts).sort_index(); df=df[~df.index.duplicated(keep='first')]
    return df

def to_bars_rth(mdf,bar_min):
    rth=mdf[(mdf.index.time>=pd.Timestamp(RTH_OPEN).time())&(mdf.index.time<pd.Timestamp(RTH_CLOSE).time())]
    agg=rth.resample(f'{bar_min}min').agg({'Open':'first','High':'max','Low':'min','Close':'last','Volume':'sum'}).dropna()
    agg=agg[(agg.index.time>=pd.Timestamp(RTH_OPEN).time())&(agg.index.time<pd.Timestamp(RTH_CLOSE).time())]
    return agg

# ---- precompute per-ticker, per-bar-timeframe arrays once ----
@functools.lru_cache(maxsize=8)
def get_bars(tk, bar_min):
    return to_bars_rth(load_minute(tk), bar_min)

# VECTORIZED ORB: iterate days but inner trade scan is small (<=78 bars/day); ATR precomputed on full series.
def run_orb(tk, or_min, bar_min, side, target_mult, stop_mode, atr_k=2.0, friction=TOTAL_FRICTION):
    df=get_bars(tk,bar_min)
    atr14=IND.atr(df,14).values
    idx=df.index
    O=df['Open'].values;H=df['High'].values;L=df['Low'].values;C=df['Close'].values
    daynorm=idx.normalize()
    # group bar positions by day
    day_codes,day_uniq=pd.factorize(daynorm)
    tsec=(idx.hour*3600+idx.minute*60).values
    open_sec=9*3600+30*60
    or_end_sec=open_sec+or_min*60
    nea_sec=int(NO_ENTRY_AFTER.split(':')[0])*3600+int(NO_ENTRY_AFTER.split(':')[1])*60
    trades=[]
    # iterate via slicing positions per day
    order=np.argsort(day_codes,kind='stable')
    # positions are already sorted by time since idx sorted; build day boundaries
    n=len(df)
    starts={}
    # build contiguous ranges (idx sorted so each day contiguous)
    bnds=np.where(np.diff(day_codes)!=0)[0]+1
    seg_starts=np.concatenate([[0],bnds]); seg_ends=np.concatenate([bnds,[n]])
    for s,e in zip(seg_starts,seg_ends):
        sl=slice(s,e)
        ds=tsec[sl]
        if e-s<5: continue
        or_mask=(ds>=open_sec)&(ds<or_end_sec)
        if not or_mask.any(): continue
        or_high=H[sl][or_mask].max(); or_low=L[sl][or_mask].min(); or_size=or_high-or_low
        if or_size<=0: continue
        post_mask=(ds>=or_end_sec)&(ds<=nea_sec)
        post_pos=np.nonzero(post_mask)[0]  # relative to segment
        entry_rel=None; side_taken=None
        for pr in post_pos:
            ap=s+pr
            if ap+1>=e: break
            cl=C[ap]
            if side in ('long','both') and cl>or_high: entry_rel=ap+1; side_taken='long'; break
            if side in ('short','both') and cl<or_low: entry_rel=ap+1; side_taken='short'; break
        if entry_rel is None: continue
        entry_px=O[entry_rel]
        atr_at=atr14[entry_rel-1]
        if not np.isfinite(atr_at) or atr_at<=0: atr_at=or_size
        if side_taken=='long':
            tgt=entry_px+target_mult*or_size
            stp=or_low if stop_mode=='or' else entry_px-atr_k*atr_at
        else:
            tgt=entry_px-target_mult*or_size
            stp=or_high if stop_mode=='or' else entry_px+atr_k*atr_at
        exit_px=None; reason='close'
        for q in range(entry_rel,e):
            bh=H[q]; bl=L[q]
            if side_taken=='long':
                hs=bl<=stp; ht=bh>=tgt
                if hs and ht: exit_px=stp; reason='stop(amb)'; break
                if hs: exit_px=stp; reason='stop'; break
                if ht: exit_px=tgt; reason='target'; break
            else:
                hs=bh>=stp; ht=bl<=tgt
                if hs and ht: exit_px=stp; reason='stop(amb)'; break
                if hs: exit_px=stp; reason='stop'; break
                if ht: exit_px=tgt; reason='target'; break
        close_px=C[e-1]
        if exit_px is None: exit_px=close_px; reason='close'
        if side_taken=='long':
            gross=(exit_px-entry_px)/entry_px; bh_ret=(close_px-entry_px)/entry_px
        else:
            gross=(entry_px-exit_px)/entry_px; bh_ret=(entry_px-close_px)/entry_px
        trades.append((day_uniq[day_codes[s]], side_taken, idx[entry_rel].value, entry_px, exit_px,
                       gross-friction, gross, reason, bh_ret, or_size/entry_px))
    cols=['date','side','entry_ts','entry_px','exit_px','ret_net','ret_gross','reason','bh_ret','or_size_pct']
    return pd.DataFrame(trades,columns=cols)

def winrate(x): return float(np.mean(x>0)) if len(x) else np.nan
def expc(x): return float(np.mean(x)) if len(x) else np.nan
def profit_factor(x):
    g=x[x>0].sum(); ls=-x[x<0].sum(); return float(g/ls) if ls>0 else np.inf
def max_dd(x):
    eq=np.cumsum(x); peak=np.maximum.accumulate(eq); return float((eq-peak).min()) if len(x) else np.nan
def block_boot_stat(vals,days,fn,reps=2000):
    uniq=np.unique(days); by={d:vals[days==d] for d in uniq}; out=np.empty(reps)
    for r in range(reps):
        pick=RNG.choice(uniq,size=len(uniq),replace=True)
        out[r]=fn(np.concatenate([by[d] for d in pick]))
    return out
def ci(b,lo=2.5,hi=97.5): return float(np.nanpercentile(b,lo)),float(np.nanpercentile(b,hi))
def daykey_arr(dates,off):
    dt=pd.DatetimeIndex(pd.to_datetime(pd.Series(dates).values))
    if dt.tz is not None: dt=dt.tz_localize(None)
    return dt.normalize().values.astype('datetime64[D]').astype(np.int64)+off

CACHE_TRADES={}
def build(side,target_mult=1.0,stop_mode='or',atr_k=2.0,or_min=OR_MIN,bar_min=BAR_MIN):
    key=(side,target_mult,stop_mode,atr_k,or_min,bar_min)
    if key in CACHE_TRADES: return CACHE_TRADES[key]
    out={tk:run_orb(tk,or_min,bar_min,side,target_mult,stop_mode,atr_k) for tk in ['SPY','QQQ','IWM']}
    CACHE_TRADES[key]=out; return out
def pool(tbt,tickers):
    frames=[]
    for i,tk in enumerate(tickers):
        t=tbt[tk].copy()
        if len(t)==0: continue
        t['dk']=daykey_arr(t['date'],i*10**7); t['tk']=tk; frames.append(t)
    return pd.concat(frames,ignore_index=True) if frames else pd.DataFrame()

log("="*108)
log("OPENING-RANGE BREAKOUT (ORB) ADJUDICATION | OR=%dmin %dmin-bars | fill=next-bar-open | cost=%d.0bp+%d.0bp slip | hold->16:00"
    %(OR_MIN,BAR_MIN,COST_RT*1e4,SLIP_1BP*1e4))
log("="*108)
for tk in ['SPY','QQQ','IWM']:
    b=get_bars(tk,BAR_MIN); log(f"  {tk}: {len(b)} {BAR_MIN}-min RTH bars  {b.index.min()}..{b.index.max()}")

PRIMARY=build('long',1.0,'or'); PRIMARY_BOTH=build('both',1.0,'or')
pl_long=pool(PRIMARY,['SPY','QQQ','IWM']); pl_both=pool(PRIMARY_BOTH,['SPY','QQQ','IWM'])

def summary(df,label):
    if len(df)==0: log(f"  {label}: NO TRADES"); return None
    r=df['ret_net'].values; w=r[r>0]; ls=r[r<=0]
    log(f"  {label:28s} n={len(r):4d} win={winrate(r):.1%} avgW={(w.mean()*100 if len(w) else 0):+.3f}% "
        f"avgL={(ls.mean()*100 if len(ls) else 0):+.3f}% PF={profit_factor(r):.2f} exp={expc(r)*100:+.4f}% maxDD={max_dd(r)*100:.2f}%")
    return dict(n=len(r),win=winrate(r),avgW=float(w.mean()) if len(w) else 0.0,avgL=float(ls.mean()) if len(ls) else 0.0,
                pf=profit_factor(r),exp=expc(r),maxdd=max_dd(r))

log("\n"+"="*108); log("[CKPT 1] POSITIVE EXPECTANCY AFTER COST (net %d.0bp + %d.0bp slip)?"%(COST_RT*1e4,SLIP_1BP*1e4)); log("="*108)
S_long=summary(pl_long,"LONG-only POOLED"); S_both=summary(pl_both,"LONG+SHORT POOLED")
log("  --- per side (both) ---")
if len(pl_both):
    for s in ['long','short']: summary(pl_both[pl_both['side']==s],f"  {s} leg")
if len(pl_long):
    be=block_boot_stat(pl_long['ret_net'].values,pl_long['dk'].values,expc)
    bw=block_boot_stat(pl_long['ret_net'].values,pl_long['dk'].values,winrate)
    el,eh=ci(be); wl,wh=ci(bw)
    log(f"  LONG-only POOLED day-block CI: exp/trade CI[{el*100:+.4f}%,{eh*100:+.4f}%]  win CI[{wl:.1%},{wh:.1%}]")
    log(f"  => EXPECTANCY {'POSITIVE' if expc(pl_long['ret_net'].values)>0 else 'NEGATIVE'}; "
        f"CI {'EXCLUDES 0 (+)' if el>0 else ('EXCLUDES 0 (-)' if eh<0 else 'SPANS 0 (indistinct)')}")

log("\n"+"="*108); log("[CKPT 2] BEAT BUY-AND-HOLD over identical entry->close windows? (paired diff, day-block CI)"); log("="*108)
def ckpt2(pl,label):
    if len(pl)==0: log(f"  {label}: no trades"); return
    orb=pl['ret_net'].values; bh=pl['bh_ret'].values; dk=pl['dk'].values; diff=orb-bh
    bd=block_boot_stat(diff,dk,np.mean); dl,dh=ci(bd)
    log(f"  {label:18s} n={len(pl):4d} ORB_net mean={orb.mean()*100:+.4f}% win={winrate(orb):.1%} | B&H mean={bh.mean()*100:+.4f}% win={winrate(bh):.1%}")
    log(f"     DIFF(ORB-B&H) mean={diff.mean()*100:+.4f}% CI[{dl*100:+.4f}%,{dh*100:+.4f}%] -> "
        f"{'ORB BEATS B&H' if dl>0 else ('B&H BEATS ORB' if dh<0 else 'INDISTINGUISHABLE (CI spans 0)')}")
ckpt2(pl_long,"LONG-only POOLED"); ckpt2(pool(PRIMARY,['SPY']),"LONG-only SPY"); ckpt2(pl_both,"LONG+SHORT POOLED")

log("\n"+"="*108); log("[CKPT 3] BEAT RANDOM-ENTRY (random intraday entry, same side, hold-to-close, same cost; 2000 draws)"); log("="*108)
def ckpt3(tbt,tickers,label,or_min=OR_MIN,bar_min=BAR_MIN):
    # Precompute per (ticker,day) eligible entry CLOSE->? we model random hold-to-close gross from a random eligible entry.
    obs=[]; recipe=[]   # recipe: (entries_array, close_px, side) per trade
    open_sec=9*3600+30*60; or_end_sec=open_sec+or_min*60
    nea_sec=int(NO_ENTRY_AFTER.split(':')[0])*3600+int(NO_ENTRY_AFTER.split(':')[1])*60
    for tk in tickers:
        t=tbt[tk]
        if len(t)==0: continue
        df=get_bars(tk,bar_min); idx=df.index; O=df['Open'].values; C=df['Close'].values
        tsec=(idx.hour*3600+idx.minute*60).values; daynorm=idx.normalize()
        day_codes=pd.factorize(daynorm)[0]; n=len(df)
        bnds=np.where(np.diff(day_codes)!=0)[0]+1
        seg_starts=np.concatenate([[0],bnds]); seg_ends=np.concatenate([bnds,[n]])
        seg_by_day={daynorm[s].normalize():(s,e) for s,e in zip(seg_starts,seg_ends)}
        tnorm=pd.DatetimeIndex(pd.to_datetime(t['date'])).tz_localize(None) if pd.DatetimeIndex(pd.to_datetime(t['date'])).tz is not None else pd.DatetimeIndex(pd.to_datetime(t['date']))
        for (d,side,rn) in zip(t['date'].values, t['side'].values, t['ret_net'].values):
            obs.append(rn)
            dd=pd.Timestamp(d).normalize()
            if dd.tz is not None: dd=dd.tz_localize(None)
            # match by tz-naive normalized day
            key=None
            for k in seg_by_day:
                kk=k.tz_localize(None) if k.tz is not None else k
                if kk==dd: key=k; break
            if key is None: recipe.append((np.array([]),np.nan,side)); continue
            s,e=seg_by_day[key]
            ds=tsec[s:e]; elig=np.nonzero((ds>=or_end_sec)&(ds<=nea_sec))[0]
            elig=elig[elig< (e-s-1)]  # need next bar for fill
            entries=O[s+elig+1] if len(elig) else np.array([])
            close_px=C[e-1]
            recipe.append((entries,close_px,side))
    obs=np.array(obs)
    if len(obs)==0: log(f"  {label}: no trades"); return
    obs_win=winrate(obs); obs_exp=expc(obs)
    nw=np.empty(2000); ne=np.empty(2000)
    for r in range(2000):
        draws=[]
        for entries,close_px,side in recipe:
            if len(entries)==0 or not np.isfinite(close_px): continue
            ep=entries[RNG.integers(len(entries))]
            g=(close_px-ep)/ep if side=='long' else (ep-close_px)/ep
            draws.append(g-TOTAL_FRICTION)
        agg=np.array(draws); nw[r]=winrate(agg); ne[r]=expc(agg)
    p_win=(np.sum(nw>=obs_win)+1)/(len(nw)+1); p_exp=(np.sum(ne>=obs_exp)+1)/(len(ne)+1)
    log(f"  {label:18s} ORB: win={obs_win:.1%} exp={obs_exp*100:+.4f}%")
    log(f"     NULL win mean={nw.mean():.1%} [2.5={np.percentile(nw,2.5):.1%},97.5={np.percentile(nw,97.5):.1%}] p(win>=obs)={p_win:.4f}")
    log(f"     NULL exp mean={ne.mean()*100:+.4f}% [97.5={np.percentile(ne,97.5)*100:+.4f}%] p(exp>=obs)={p_exp:.4f}")
    log(f"     => {'BEATS random-entry (p<0.05 on exp)' if p_exp<0.05 else 'INSIDE null band (p>=0.05) -> drift/noise, not a timing edge'}")
ckpt3(PRIMARY,['SPY','QQQ','IWM'],"LONG-only POOLED"); ckpt3(PRIMARY,['SPY'],"LONG-only SPY")

log("\n"+"="*108); log("[CKPT 4] YEAR-BY-YEAR (LONG-only POOLED) — does one year carry the edge?"); log("="*108)
if len(pl_long):
    pl_long['year']=pd.to_datetime(pl_long['date']).dt.year
    log(f"  {'year':6s} {'n':>5s} {'win':>7s} {'exp/trade':>11s} {'PF':>6s} {'cum_net':>9s}")
    for y in sorted(pl_long['year'].unique()):
        sub=pl_long[pl_long['year']==y]['ret_net'].values
        log(f"  {y:<6d} {len(sub):5d} {winrate(sub):7.1%} {expc(sub)*100:+10.4f}% {profit_factor(sub):6.2f} {sub.sum()*100:+8.3f}%")

log("\n"+"="*108); log("[CKPT 5] PER-TICKER (LONG-only) — works across tickers, or clean on SPY alone?"); log("="*108)
log(f"  {'tk':5s} {'n':>5s} {'win':>7s} {'exp/trade':>11s} {'PF':>6s} {'maxDD':>8s} {'win CI(day-block)':>22s}")
for tk in ['SPY','QQQ','IWM']:
    t=PRIMARY[tk]
    if len(t)==0: log(f"  {tk}: no trades"); continue
    r=t['ret_net'].values; dk=daykey_arr(t['date'],0)
    bw=block_boot_stat(r,dk,winrate); wl,wh=ci(bw)
    log(f"  {tk:5s} {len(r):5d} {winrate(r):7.1%} {expc(r)*100:+10.4f}% {profit_factor(r):6.2f} {max_dd(r)*100:7.2f}%   [{wl:.1%},{wh:.1%}]")

log("\n"+"="*108); log("[CKPT 6] PARAMETER NEIGHBORHOOD (LONG-only POOLED). Stable or fragile?"); log("="*108)
log(f"  {'OR':>4s} {'tgt':>5s} {'stop':>8s} {'n':>5s} {'win':>7s} {'exp/trade':>11s} {'PF':>6s}")
neigh=[]
for orm in [15,30,60]:
    for tgt in [0.5,1.0,1.5,2.0]:
        for stop_mode,atr_k,sl_lbl in [('or',None,'OR-opp'),('atr',1.5,'1.5ATR'),('atr',2.0,'2.0ATR'),('atr',3.0,'3.0ATR')]:
            bt=build('long',tgt,stop_mode,atr_k if atr_k else 2.0,or_min=orm)
            pl=pool(bt,['SPY','QQQ','IWM'])
            if len(pl)==0: continue
            r=pl['ret_net'].values; neigh.append((orm,tgt,sl_lbl,len(r),winrate(r),expc(r),profit_factor(r)))
            log(f"  {orm:>4d} {tgt:>5.1f} {sl_lbl:>8s} {len(r):5d} {winrate(r):7.1%} {expc(r)*100:+10.4f}% {profit_factor(r):6.2f}")
exps=np.array([x[5] for x in neigh])
log(f"\n  Neighborhood: {(exps>0).sum()}/{len(exps)} configs positive; median exp/trade={np.median(exps)*100:+.4f}% "
    f"best={exps.max()*100:+.4f}% worst={exps.min()*100:+.4f}%")
log(f"  => {'STABLE (>70% positive)' if (exps>0).mean()>0.7 else 'FRAGILE (sign/magnitude unstable across neighborhood)'}")
log("\n"+"="*108); log("DONE."); log("="*108)
