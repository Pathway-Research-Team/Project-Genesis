# [calibration-regime-scientist 2026-06-24] PW1 re-validate v3: FAST (pre-group minute bars by day).
#   Corrected settlement, 09:45 vs 10:00-restrike entry, day-block CI. SPY minute year-split handled.
# Honest caveat: 10:00-restrike uses the SAME 09:45 quotes at the 10:00 spot (no 10:00 chain cached) ->
#   bounds the strike/breach effect of moving to the true decision bar; does NOT add 09:45->10:00 theta decay.
import pandas as pd, numpy as np, os, glob
CACHE='ml/experiments/.cache'; YEARS=[2021,2022,2023,2024,2025,2026]; TICKERS=['SPY','QQQ','IWM']
OTM=0.003; WIDTH_PCT=0.005; FEE=0.02
RNG=np.random.default_rng(42)

def load_preds():
    fr=[]
    for y in YEARS:
        d=pd.read_parquet(f'{CACHE}/wf_preds_early_{y}_honest.parquet'); d['year']=y; fr.append(d)
    p=pd.concat(fr,ignore_index=True); p['day']=pd.to_datetime(p['day']).dt.strftime('%Y%m%d'); return p

def load_min_byday(tk):
    fs=sorted(glob.glob(f'{CACHE}/min_{tk}_*.parquet'))
    m=pd.concat([pd.read_parquet(f) for f in fs])
    m=m[~m.index.duplicated(keep='first')].sort_index()
    out={}
    # key by YYYYMMDD; capture 09:45-close, 10:00-close, eod-close cheaply
    g=m.groupby(m.index.strftime('%Y%m%d'))
    t945=pd.Timestamp('09:45').time(); t1000=pd.Timestamp('10:00').time()
    for day,d0 in g:
        a=d0[d0.index.time<=t945]; b=d0[d0.index.time<=t1000]
        if len(a)==0 or len(b)==0: continue
        out[day]=(a.Close.iloc[-1], b.Close.iloc[-1], d0.Close.iloc[-1])
    return out

def chain(tk,day):
    f=f'{CACHE}/opt0dte_{tk}_{day}.parquet'; return pd.read_parquet(f) if os.path.exists(f) else None

def pick(ch,target):
    s=ch[ch.strike<=target]
    if len(s)==0: return None
    return s.iloc[(s.strike-target).abs().argmin()]

def day_block_ci(pnl,days,iters=3000):
    uniq=np.array(sorted(set(days))); arrs={d:[] for d in uniq}
    for v,d in zip(pnl,days): arrs[d].append(v)
    arrs={d:np.array(v) for d,v in arrs.items()}; n=len(uniq); means=[]
    for _ in range(iters):
        samp=RNG.choice(uniq,size=n,replace=True)
        means.append(np.concatenate([arrs[d] for d in samp]).mean())
    return np.percentile(means,[2.5,97.5])

def run(tk,gate,entry='0945'):
    preds=PREDS[(PREDS.ticker==tk)&(PREDS.prob>=gate)]; byday=MIN[tk]; rows=[]
    for _,r in preds.iterrows():
        if r.day not in byday: continue
        ch=chain(tk,r.day)
        if ch is None: continue
        s945,s1000,eod=byday[r.day]
        spot=s1000 if entry=='1000' else s945
        sp=pick(ch,spot*(1-OTM)); lp=pick(ch,spot*(1-OTM-WIDTH_PCT))
        if sp is None or lp is None or sp.strike<=lp.strike: continue
        W=sp.strike-lp.strike; credit=sp.bid-lp.ask
        if credit<=0: continue
        owed=min(max(sp.strike-eod,0)-max(lp.strike-eod,0),W)
        rows.append((r.day,credit-owed-2*FEE,r.year))
    if not rows: return None
    dfp=pd.DataFrame(rows,columns=['day','pnl','year'])
    lo,hi=day_block_ci(dfp.pnl.values,dfp.day.values)
    return dict(n=len(dfp),mean=dfp.pnl.mean(),lo=lo,hi=hi,win=(dfp.pnl>0).mean(),
                yearly=dfp.groupby('year').pnl.mean())

PREDS=load_preds(); MIN={tk:load_min_byday(tk) for tk in TICKERS}
print("="*96)
print("PW1 v3 — corrected settlement, 09:45 vs 10:00-RESTRIKE entry, day-block CI n=3000")
print(f"short {OTM*100:.2f}% OTM, width {WIDTH_PCT*100:.2f}%, short@bid/long@ask, $0.02/leg")
print("="*96)
for tk in TICKERS:
    print(f"\n############### {tk} ###############")
    for gate in [0.50,0.60,0.65,0.70]:
        a=run(tk,gate,'0945'); b=run(tk,gate,'1000')
        if a is None: print(f"  gate>={gate:.2f}: no trades"); continue
        sa='*' if a['lo']>0 else ' '; sb='*' if (b and b['lo']>0) else ' '
        print(f"  gate>={gate:.2f} @0945: n={a['n']:4d} {a['mean']:+.4f} CI[{a['lo']:+.4f},{a['hi']:+.4f}]{sa} win={a['win']:.3f}")
        if b: print(f"             @1000: n={b['n']:4d} {b['mean']:+.4f} CI[{b['lo']:+.4f},{b['hi']:+.4f}]{sb} win={b['win']:.3f}")
        if gate==0.65:
            print("             @0945 yearly: "+' '.join(f"{int(y)}:{v:+.3f}" for y,v in a['yearly'].items()))
            if b: print("             @1000 yearly: "+' '.join(f"{int(y)}:{v:+.3f}" for y,v in b['yearly'].items()))
