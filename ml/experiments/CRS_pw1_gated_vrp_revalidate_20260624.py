# [calibration-regime-scientist 2026-06-24] PW1 re-validation in MY lane: corrected-settlement V6-gated 0DTE
#   put-spread seller, day-block CI, gate sweep, + the 09:45->10:00 underlying-drift parity probe.
# Reason: verify (not trust) the architect's tail-gate numbers on real cached ThetaData; quantify the timing leak.
# Revisit: stable throwaway desk script.
import pandas as pd, numpy as np, os, glob
CACHE='ml/experiments/.cache'; YEARS=[2021,2022,2023,2024,2025,2026]; TICKERS=['SPY','QQQ','IWM']
OTM=0.003   # 0.30% OTM short put
WIDTH_PCT=0.005  # long put 0.5% below short (defined risk). width in $ = spot*WIDTH_PCT
FEE=0.02   # $/share/leg roundtrip-ish per pathway
RNG=np.random.default_rng(42)

def load_preds():
    fr=[]
    for y in YEARS:
        f=f'{CACHE}/wf_preds_early_{y}_honest.parquet'
        if os.path.exists(f):
            d=pd.read_parquet(f); d['year']=y; fr.append(d)
    p=pd.concat(fr,ignore_index=True)
    p['day']=pd.to_datetime(p['day']).dt.strftime('%Y%m%d')
    return p

def load_min(tk):
    g=sorted(glob.glob(f'{CACHE}/min_{tk}_2019-06-01_*.parquet'))
    # prefer the longest-range file
    f=[x for x in g if '2026-06-10' in x] or g
    return pd.read_parquet(f[-1])

def chain(tk,day):
    f=f'{CACHE}/opt0dte_{tk}_{day}.parquet'
    return pd.read_parquet(f) if os.path.exists(f) else None

def pick(chain_df, target_strike):
    # nearest available strike <= target (true OTM put short)
    s=chain_df.copy(); s=s[s.strike<=target_strike]
    if len(s)==0: return None
    r=s.iloc[(s.strike-target_strike).abs().argmin()]
    return r

def day_block_ci(per_day_pnl, days, iters=3000):
    # cluster bootstrap by trading day
    uniq=np.array(sorted(set(days)))
    by={d:[] for d in uniq}
    for v,d in zip(per_day_pnl,days): by[d].append(v)
    arrs={d:np.array(by[d]) for d in uniq}
    means=[]
    n=len(uniq)
    for _ in range(iters):
        samp=RNG.choice(uniq,size=n,replace=True)
        vals=np.concatenate([arrs[d] for d in samp])
        means.append(vals.mean())
    lo,hi=np.percentile(means,[2.5,97.5])
    return lo,hi

def run(tk, gate):
    preds=PREDS[PREDS.ticker==tk]
    mn=MIN[tk]
    rows=[]
    drift_bp=[]
    for _,r in preds.iterrows():
        if r.prob < gate: continue
        day=r.day
        ch=chain(tk,day)
        if ch is None: continue
        dts=pd.Timestamp(day[:4]+'-'+day[4:6]+'-'+day[6:], tz='America/New_York')
        d0=mn[(mn.index.normalize()==dts)]
        if len(d0)==0: continue
        # spot at 09:45 (entry reference for the cached chain)
        s945=d0[d0.index.time<=pd.Timestamp('09:45').time()]
        s1000=d0[d0.index.time<=pd.Timestamp('10:00').time()]
        if len(s945)==0 or len(s1000)==0: continue
        spot945=s945.Close.iloc[-1]; spot1000=s1000.Close.iloc[-1]
        drift_bp.append((spot1000/spot945-1)*1e4)
        eod=d0.Close.iloc[-1]
        Kshort=spot945*(1-OTM)
        Klong=spot945*(1-OTM-WIDTH_PCT)
        sp=pick(ch,Kshort); lp=pick(ch,Klong)
        if sp is None or lp is None or sp.strike<=lp.strike: continue
        W=sp.strike-lp.strike
        # conservative fills: sell short@bid, buy long@ask
        credit=sp.bid - lp.ask
        if credit<=0: continue
        # CORRECTED settlement: owed = min( max(Kshort-eod,0)-max(Klong-eod,0), W )
        owed=min(max(sp.strike-eod,0)-max(lp.strike-eod,0), W)
        pnl=credit - owed - 2*FEE   # 2 legs fee
        rows.append((day, pnl, r.year))
    if not rows: return None
    dfp=pd.DataFrame(rows,columns=['day','pnl','year'])
    lo,hi=day_block_ci(dfp.pnl.values, dfp.day.values)
    win=(dfp.pnl>0).mean()
    yearly=dfp.groupby('year').pnl.mean()
    return dict(n=len(dfp), mean=dfp.pnl.mean(), lo=lo, hi=hi, win=win,
                yearly=yearly, drift_bp=np.array(drift_bp))

PREDS=load_preds()
MIN={tk:load_min(tk) for tk in TICKERS}

print("="*92)
print("PW1 corrected-settlement V6-gated 0DTE put-spread (short@bid/long@ask, $0.02/leg, day-block CI n=3000)")
print(f"short {OTM*100:.2f}% OTM, width {WIDTH_PCT*100:.2f}% of spot, entry-ref=09:45 cached chain")
print("="*92)
for tk in TICKERS:
    print(f"\n############### {tk} ###############")
    for gate in [0.50,0.55,0.60,0.65,0.70,0.75]:
        res=run(tk,gate)
        if res is None: print(f"  gate>={gate:.2f}: no trades"); continue
        sig='*' if res['lo']>0 else ' '
        print(f"  gate>={gate:.2f}: n={res['n']:4d} mean={res['mean']:+.4f}/sh "
              f"CI[{res['lo']:+.4f},{res['hi']:+.4f}]{sig} win={res['win']:.3f}")
        if gate in (0.50,0.65):
            yr=' '.join(f"{int(y)}:{v:+.3f}" for y,v in res['yearly'].items())
            print(f"            yearly: {yr}")
            d=res['drift_bp']
            print(f"            09:45->10:00 underlying drift on gated days: mean={d.mean():+.2f}bp "
                  f"median={np.median(d):+.2f}bp p5/p95=[{np.percentile(d,5):+.1f},{np.percentile(d,95):+.1f}]bp")
