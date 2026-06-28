# [edge-prosecutor 2026-06-23] Throwaway re-verification of 2026-06-17 vwap-reclaim-rejection KILL.
# Reason: confirm recorded negative-expectancy numbers reproduce from CACHED minute data (no API),
#         and stress-test the leakage classes (decision-bar, cost, multiple-testing).
# Revisit: disposable; delete after audit.
import os, glob
import numpy as np, pandas as pd

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache')
COST = 5e-4
RNG = np.random.default_rng(20260617)
CORE = ['SPY', 'QQQ', 'IWM']
ENTRY_START = pd.Timestamp('09:45').time()
ENTRY_END = pd.Timestamp('15:30').time()

def load_minute_cached(tk):
    if tk == 'SPY':
        files = sorted(glob.glob(f"{CACHE}/min_SPY_20??-01-01_20??-12-31.parquet"))
        files += [f"{CACHE}/min_SPY_2019-06-01_2019-12-31.parquet", f"{CACHE}/min_SPY_2026-01-01_2026-06-10.parquet"]
        files = [f for f in files if os.path.exists(f)]
        parts = [pd.read_parquet(f) for f in files]
        out = pd.concat(parts).sort_index()
    else:
        out = pd.read_parquet(f"{CACHE}/min_{tk}_2019-06-01_2026-06-10.parquet").sort_index()
    return out[~out.index.duplicated(keep='first')]

def to_nm_rth(mdf, n):
    rth = mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) & (mdf.index.time < pd.Timestamp('16:00').time())]
    agg = rth.resample(f'{n}min').agg({'Open':'first','High':'max','Low':'min','Close':'last','Volume':'sum'}).dropna()
    return agg[(agg.index.time >= pd.Timestamp('09:30').time()) & (agg.index.time < pd.Timestamp('16:00').time())]

def day_groups(df):
    keys = pd.to_datetime(df.index).normalize()
    for k, idx in df.groupby(keys).groups.items():
        yield k, df.loc[idx].sort_index()

def session_vwap(d):
    tp = (d['High'].values + d['Low'].values + d['Close'].values)/3.0
    v = d['Volume'].values.astype(float)
    cpv = np.cumsum(tp*v); cv = np.cumsum(v); cv[cv==0]=np.nan
    return cpv/cv

def gen_trades(dfn, kind):
    trades=[]
    for k,d in day_groups(dfn):
        if len(d)<5: continue
        vw=session_vwap(d); O_=d['Open'].values; H=d['High'].values; L=d['Low'].values; C=d['Close'].values
        tt=d.index.time; eod=C[-1]; sig_i=None; direction=0
        for i in range(1,len(d)-1):
            if not (ENTRY_START<=tt[i]<=ENTRY_END): continue
            if kind=='reclaim':
                if C[i-1]<vw[i-1] and C[i]>vw[i]: sig_i,direction=i,+1; break
            elif kind=='loss':
                if C[i-1]>vw[i-1] and C[i]<vw[i]: sig_i,direction=i,-1; break
            elif kind=='support':
                if C[i]>vw[i] and L[i]<=vw[i] and C[i-1]>vw[i-1]: sig_i,direction=i,+1; break
            elif kind=='reject':
                if C[i]<vw[i] and H[i]>=vw[i] and C[i-1]<vw[i-1]: sig_i,direction=i,-1; break
        if sig_i is None: continue
        entry=O_[sig_i+1]
        if entry<=0: continue
        # signal bar close time (the decision bar) and entry bar open time -> verify no lookahead
        gross=direction*(eod-entry)/entry
        trades.append(dict(date=k,dir=direction,gross=gross,net=gross-COST,year=pd.Timestamp(k).year,
                           sig_t=str(tt[sig_i]), ent_t=str(tt[sig_i+1])))
    return trades

def expc(x): return float(np.mean(x)) if len(x) else float('nan')
def winrate(x): return float(np.mean(np.asarray(x)>0)) if len(x) else float('nan')

def block_boot(net, days, reps=1000):
    uniq=np.unique(days); by={d:net[days==d] for d in uniq}; out=np.empty(reps)
    for r in range(reps):
        pick=RNG.choice(uniq,size=len(uniq),replace=True)
        out[r]=np.mean(np.concatenate([by[d] for d in pick]))
    return out

bars={5:{},15:{}}
print("loading cached minute bars (no API)...", flush=True)
for tk in CORE:
    m=load_minute_cached(tk)
    bars[5][tk]=to_nm_rth(m,5); bars[15][tk]=to_nm_rth(m,15)
    print(f"  {tk}: {m.index.min()} .. {m.index.max()}", flush=True)

KINDS=[('reclaim','reclaim-long'),('loss','loss-short'),('support','support-long'),('reject','reject-short')]
print(f"\n{'cell':<22}{'n':>6}{'win':>6}{'exp/t%':>9}{'ci_lo%':>9}{'ci_hi%':>9}{'@10bp%':>9}  decision-bar-check")
print("="*95)
worst_sig_after_entry=0
for tf in (5,15):
    for kind,label in KINDS:
        pooled=[]
        for tk in CORE: pooled+=gen_trades(bars[tf][tk],kind)
        net=np.array([t['net'] for t in pooled])
        days=np.array([np.datetime64(pd.Timestamp(t['date']),'D').astype('int64') for t in pooled])
        boot=block_boot(net,days,reps=1000)
        lo,hi=np.percentile(boot,2.5),np.percentile(boot,97.5)
        net10=net-(10e-4-COST)
        # decision-bar audit: entry time must be strictly AFTER signal time
        bad=sum(1 for t in pooled if t['ent_t']<=t['sig_t'])
        worst_sig_after_entry=max(worst_sig_after_entry,bad)
        print(f"{label+'-'+str(tf)+'m':<22}{len(net):>6}{winrate(net):>6.0%}{expc(net)*100:>+9.3f}{lo*100:>+9.3f}{hi*100:>+9.3f}{expc(net10)*100:>+9.3f}  entry<=sig:{bad}")
print(f"\nDECISION-BAR LOOKAHEAD AUDIT: max(entry_time<=signal_time) across all cells = {worst_sig_after_entry} (0 = clean, entry is strictly next bar)")
