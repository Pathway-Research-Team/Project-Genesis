# [calibration-regime-scientist 2026-06-24] PW1 vs the M2-killer controls, in MY lane:
#   (1) regime-blind RANDOM-DROP null: does the V6 gate beat dropping the SAME count at random?
#   (2) plain higher-cutoff is N/A here (the gate IS a prob cutoff) — instead test the DRIFT CONFOUND:
#       does a NAIVE up-drift filter (underlying already up 09:30->09:45) match the V6 gate? If yes, the
#       "edge" is drift selection, not V6 calibration skill.
import pandas as pd, numpy as np, os, glob
CACHE='ml/experiments/.cache'; YEARS=[2021,2022,2023,2024,2025,2026]
OTM=0.003; WIDTH_PCT=0.005; FEE=0.02; RNG=np.random.default_rng(7)

def load_preds():
    fr=[]
    for y in YEARS:
        d=pd.read_parquet(f'{CACHE}/wf_preds_early_{y}_honest.parquet'); d['year']=y; fr.append(d)
    p=pd.concat(fr,ignore_index=True); p['day']=pd.to_datetime(p['day']).dt.strftime('%Y%m%d'); return p
def load_min_byday(tk):
    fs=sorted(glob.glob(f'{CACHE}/min_{tk}_*.parquet'))
    m=pd.concat([pd.read_parquet(f) for f in fs]); m=m[~m.index.duplicated(keep='first')].sort_index()
    out={}; t930=pd.Timestamp('09:30').time(); t945=pd.Timestamp('09:45').time()
    for day,d0 in m.groupby(m.index.strftime('%Y%m%d')):
        a=d0[d0.index.time<=t945]
        op=d0[d0.index.time>=t930]
        if len(a)==0 or len(op)==0: continue
        open930=op.Open.iloc[0]
        out[day]=(a.Close.iloc[-1], d0.Close.iloc[-1], open930)  # spot945, eod, open
    return out
def chain(tk,day):
    f=f'{CACHE}/opt0dte_{tk}_{day}.parquet'; return pd.read_parquet(f) if os.path.exists(f) else None
def pick(ch,t):
    s=ch[ch.strike<=t]; return None if len(s)==0 else s.iloc[(s.strike-t).abs().argmin()]
def pnl_one(tk,day,byday):
    if day not in byday: return None
    ch=chain(tk,day)
    if ch is None: return None
    spot,eod,_=byday[day]
    sp=pick(ch,spot*(1-OTM)); lp=pick(ch,spot*(1-OTM-WIDTH_PCT))
    if sp is None or lp is None or sp.strike<=lp.strike: return None
    W=sp.strike-lp.strike; credit=sp.bid-lp.ask
    if credit<=0: return None
    owed=min(max(sp.strike-eod,0)-max(lp.strike-eod,0),W)
    return credit-owed-2*FEE

PREDS=load_preds()
for tk in ['SPY','QQQ']:   # the two gradeable tickers
    byday=load_min_byday(tk)
    sub=PREDS[PREDS.ticker==tk].copy()
    # all tradeable days (chain exists), with pnl + prob + early-drift confound
    recs=[]
    for _,r in sub.iterrows():
        p=pnl_one(tk,r.day,byday)
        if p is None or r.day not in byday: continue
        spot945,eod,open930=byday[r.day]
        early_drift=(spot945/open930-1)   # 09:30->09:45 move (point-in-time at 09:45, no peek)
        recs.append((r.day,r.prob,p,early_drift,r.year))
    D=pd.DataFrame(recs,columns=['day','prob','pnl','edrift','year'])
    GATE=0.65
    gated=D[D.prob>=GATE]; k=len(gated); allpnl=D.pnl.values; gmean=gated.pnl.mean()
    # (1) random-drop null: pick k of all days at random, 5000x
    null=np.array([RNG.choice(allpnl,size=k,replace=False).mean() for _ in range(5000)])
    p_rand=(null>=gmean).mean()
    # (2) drift confound: select the k highest-early-drift days, compare mean pnl
    drift_sel=D.sort_values('edrift',ascending=False).head(k)
    # also: correlation of V6 prob with early drift (is the gate just reading momentum?)
    corr=np.corrcoef(D.prob,D.edrift)[0,1]
    print(f"\n=== {tk}  (all tradeable n={len(D)}, gate>=0.65 keeps k={k}) ===")
    print(f"  V6-gated mean pnl       = {gmean:+.4f}/sh   win={(gated.pnl>0).mean():.3f}")
    print(f"  random-drop null mean   = {null.mean():+.4f} (95%[{np.percentile(null,2.5):+.4f},{np.percentile(null,97.5):+.4f}])  p(null>=gate)={p_rand:.4f}")
    print(f"  drift-confound (top-k early-drift days) mean pnl = {drift_sel.pnl.mean():+.4f}/sh  win={(drift_sel.pnl>0).mean():.3f}")
    print(f"  corr(V6 prob, 09:30->09:45 early drift) = {corr:+.3f}  (high => gate is partly momentum)")
