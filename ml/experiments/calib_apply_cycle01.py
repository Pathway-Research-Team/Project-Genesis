# [calibration-regime-scientist 2026-06-15] Throwaway: fit isotonic+temperature on a PAST fold (2025),
# apply to 2026 holdout, measure extreme-bucket pop/acc at the FIXED 0.75 gate. Leakage-safe boundary check.
import sys, pickle, json, glob
import numpy as np, pandas as pd
sys.path.insert(0,'/Users/caylanwilcox/code/Project-Genesis/ml')
sys.path.insert(0,'/Users/caylanwilcox/code/Project-Genesis/ml/server')
from server.v6.features import build_v6_features
from sklearn.isotonic import IsotonicRegression
from scipy.optimize import minimize_scalar

CACHE='/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache'
DEC={'early':10,'late':14}

def widest(t):
    cs=sorted(glob.glob(f'{CACHE}/min_{t}_*2026-06-10.parquet'))
    # need 2025 coverage for fit fold; prefer earliest start
    cs.sort()
    return cs[0]

def ens(md,scaler,models,weights,feats,fcols):
    X=np.array([[feats.get(c,0) for c in fcols]]); X=np.nan_to_num(X)
    Xs=md[scaler].transform(X)
    return float(sum(m.predict_proba(Xs)[0][1]*weights[n] for n,m in models.items()))

def collect(t, start, end):
    md=pickle.load(open(f'/Users/caylanwilcox/code/Project-Genesis/ml/v6_models/{t.lower()}_intraday_v6.pkl','rb'))
    fcols=md['feature_cols']
    df=pd.read_parquet(widest(t)); reg=df.between_time('09:30','16:00')
    daily=[]
    for d,g in reg.groupby(reg.index.date):
        daily.append({'date':d,'o':float(g['Open'].iloc[0]),'h':float(g['High'].max()),
                      'l':float(g['Low'].min()),'c':float(g['Close'].iloc[-1]),'v':float(g['Volume'].sum()),
                      't':int(pd.Timestamp(d).value//10**6)})
    daily.sort(key=lambda b:b['date']); dd=[b['date'] for b in daily]; didx={d:i for i,d in enumerate(dd)}
    rec={'early':[],'late':[]}
    for d,g in reg.groupby(reg.index.date):
        if d<start or d>end: continue
        if d not in didx: continue
        i=didx[d]
        if i<10: continue
        dday=daily[i]; topen=dday['o']; tclose=dday['c']; lbl=1 if tclose>topen else 0
        hb=[]
        for hr,gh in g.groupby(g.index.hour):
            hb.append({'o':float(gh['Open'].iloc[0]),'h':float(gh['High'].max()),'l':float(gh['Low'].min()),
                       'c':float(gh['Close'].iloc[-1]),'v':float(gh['Volume'].sum()),
                       't':int(gh.index[0].tz_convert('UTC').value//10**6),'hour':int(hr)})
        hb.sort(key=lambda b:b['hour'])
        hist=[daily[k] for k in range(i)]
        for sess,dh in DEC.items():
            bars=[b for b in hb if b['hour']<=dh]
            if not bars: continue
            tp={'o':topen,'h':max(topen,max(b['h'] for b in bars)),'l':min(topen,min(b['l'] for b in bars)),
                'c':bars[-1]['c'],'v':sum(b['v'] for b in bars),'t':dday['t']}
            res=build_v6_features(bars,hist+[tp],topen,dh)
            if res is None: continue
            f=res[0]
            if sess=='early': p=ens(md,'scaler_early',md['models_early'],md['weights_early'],f,fcols)
            else: p=ens(md,'scaler_late',md['models_late_a'],md['weights_late_a'],f,fcols)
            rec[sess].append((str(d),p,lbl))
    return rec

def temp_fit(p,y):
    p=np.clip(np.array(p),1e-6,1-1e-6); y=np.array(y)
    def nll(T):
        z=np.log(p/(1-p))/T; q=1/(1+np.exp(-z)); q=np.clip(q,1e-9,1-1e-9)
        return -np.mean(y*np.log(q)+(1-y)*np.log(1-q))
    return minimize_scalar(nll,bounds=(0.2,5),method='bounded').x

def temp_apply(p,T):
    p=np.clip(np.array(p),1e-6,1-1e-6); z=np.log(p/(1-p))/T; return 1/(1+np.exp(-z))

def bucket(probs,labels,days):
    probs=np.array(probs); labels=np.array(labels)
    m=(probs>=0.75)|(probs<=0.25)
    if m.sum()==0: return None,0
    pr=(probs[m]>=0.5).astype(int); acc=(pr==labels[m]).mean()
    pop=len(set(d for d,k in zip(days,m) if k))
    return acc,pop

FIT_START=pd.Timestamp('2025-01-01').date(); FIT_END=pd.Timestamp('2025-12-31').date()
HO_START=pd.Timestamp('2026-01-01').date(); HO_END=pd.Timestamp('2026-06-10').date()

print(f"{'unit':10s} | {'RAW acc/pop':>14s} | {'TEMP acc/pop':>14s} | {'ISO acc/pop':>14s} | T*")
for t in ['SPY','QQQ','IWM']:
    fit=collect(t,FIT_START,FIT_END)
    ho=collect(t,HO_START,HO_END)
    for s in ['early','late']:
        fp=[x[1] for x in fit[s]]; fy=[x[2] for x in fit[s]]
        hp=[x[1] for x in ho[s]]; hy=[x[2] for x in ho[s]]; hd=[x[0] for x in ho[s]]
        if not fp or not hp: continue
        # RAW
        racc,rpop=bucket(hp,hy,hd)
        # TEMPERATURE fit on 2025, apply 2026
        T=temp_fit(fp,fy); tp=temp_apply(hp,T)
        tacc,tpop=bucket(tp,hy,hd)
        # ISOTONIC fit on 2025, apply 2026
        iso=IsotonicRegression(out_of_bounds='clip').fit(fp,fy)
        ip=iso.predict(hp)
        iacc,ipop=bucket(ip,hy,hd)
        def fmt(a,p): return f"{a:.3f}/{p:3d}" if a is not None else "  none/0"
        print(f"{t}-{s:5s} | {fmt(racc,rpop):>14s} | {fmt(tacc,tpop):>14s} | {fmt(iacc,ipop):>14s} | {T:.3f}")

# --- Day-block bootstrap CI on TEMP-calibrated extreme buckets (mirror promote_models) ---
print("\n--- TEMP-calibrated extreme-bucket bootstrap CI (1000 iters, seed 42) ---")
rng=np.random.default_rng(42)
for t in ['SPY','QQQ','IWM']:
    fit=collect(t,FIT_START,FIT_END); ho=collect(t,HO_START,HO_END)
    for s in ['early','late']:
        fp=[x[1] for x in fit[s]]; fy=[x[2] for x in fit[s]]
        hp=[x[1] for x in ho[s]]; hy=np.array([x[2] for x in ho[s]])
        if not fp or not len(hp): continue
        T=temp_fit(fp,fy); tp=temp_apply(hp,T)
        m=(tp>=0.75)|(tp<=0.25)
        if m.sum()==0: continue
        pr=(tp[m]>=0.5).astype(int); corr=(pr==hy[m]).astype(int)
        idx=rng.integers(0,len(corr),size=(1000,len(corr))); boot=corr[idx].mean(axis=1)
        lo,hi=np.percentile(boot,[2.5,97.5])
        print(f"  {t}-{s:5s} TEMP acc={corr.mean():.3f} CI95=[{lo:.3f},{hi:.3f}] pop={int(m.sum())} {'PASS' if lo>=0.70 and corr.mean()>=0.80 and m.sum()>=30 else 'CHECK'}")
