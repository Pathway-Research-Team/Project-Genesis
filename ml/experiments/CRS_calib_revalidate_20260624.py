# [calibration-regime-scientist 2026-06-24] Re-validate PW5 calibration claim on cached honest WF parquets.
# Reason: verify (not trust) the architect's isotonic-null finding; add Platt + temperature; reliability at extremes.
# Revisit: stable throwaway desk script.
import pandas as pd, numpy as np, glob, os
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from scipy.optimize import minimize_scalar

CACHE = 'ml/experiments/.cache'
YEARS = [2021,2022,2023,2024,2025,2026]
TICKERS = ['SPY','QQQ','IWM']

def load(head):
    frames=[]
    for y in YEARS:
        f=f'{CACHE}/wf_preds_{head}_{y}_honest.parquet'
        if os.path.exists(f):
            d=pd.read_parquet(f); d['year']=y; frames.append(d)
    return pd.concat(frames, ignore_index=True)

def extreme_mask(p): return (p>=0.75)|(p<=0.25)
def extreme_correct(p,y):
    # high bucket pred=1, low bucket pred=0
    pred=(p>=0.5).astype(int)
    return (pred==y)

def bucket_stats(p,y):
    m=extreme_mask(p)
    n=int(m.sum())
    if n==0: return 0,float('nan')
    acc=extreme_correct(p[m],y[m]).mean()
    return n, acc

def fit_temp(p,y):
    # temperature on logit; p in (0,1)
    eps=1e-6; pc=np.clip(p,eps,1-eps); z=np.log(pc/(1-pc))
    def nll(T):
        zz=z/max(T,1e-3); q=1/(1+np.exp(-zz)); q=np.clip(q,eps,1-eps)
        return -(y*np.log(q)+(1-y)*np.log(1-q)).mean()
    r=minimize_scalar(nll, bounds=(0.2,5.0), method='bounded')
    return r.x

def apply_temp(p,T):
    eps=1e-6; pc=np.clip(p,eps,1-eps); z=np.log(pc/(1-pc))/max(T,1e-3)
    return 1/(1+np.exp(-z))

print("="*100)
for head in ['early','late']:
    df=load(head)
    print(f"\n############### HEAD={head.upper()}  (rows={len(df)}) ###############")
    for tk in TICKERS:
        sub=df[df.ticker==tk].sort_values(['year','day']).reset_index(drop=True)
        # raw pooled extreme stats
        p_raw=sub.prob.values; y=sub.label.values.astype(int)
        n_raw,acc_raw=bucket_stats(p_raw,y)
        # PURGED WALK-FORWARD: for held-out year Y, fit calibrator on all years < Y only.
        cal_iso=np.full(len(sub),np.nan); cal_platt=np.full(len(sub),np.nan); cal_temp=np.full(len(sub),np.nan)
        for Y in YEARS:
            te=sub.year==Y; tr=sub.year<Y
            if tr.sum()<50 or te.sum()==0: continue
            ptr=sub.prob.values[tr]; ytr=sub.label.values[tr].astype(int)
            pte=sub.prob.values[te]
            # isotonic
            iso=IsotonicRegression(out_of_bounds='clip'); iso.fit(ptr,ytr)
            cal_iso[te.values]=iso.predict(pte)
            # platt
            lr=LogisticRegression(); lr.fit(ptr.reshape(-1,1),ytr)
            cal_platt[te.values]=lr.predict_proba(pte.reshape(-1,1))[:,1]
            # temperature
            T=fit_temp(ptr,ytr); cal_temp[te.values]=apply_temp(pte,T)
        # only score rows that got a WF calibration (year>=second available year)
        ok=~np.isnan(cal_iso)
        yok=y[ok]; praw_ok=p_raw[ok]
        n_raw_ok,acc_raw_ok=bucket_stats(praw_ok,yok)
        n_iso,acc_iso=bucket_stats(cal_iso[ok],yok)
        n_platt,acc_platt=bucket_stats(cal_platt[ok],yok)
        n_temp,acc_temp=bucket_stats(cal_temp[ok],yok)
        def dpop(n): return f"{(n-n_raw_ok)/n_raw_ok*100:+.1f}%" if n_raw_ok>0 else "n/a"
        print(f"\n {tk}: raw-WF-window n={n_raw_ok} acc={acc_raw_ok:.3f}")
        print(f"   ISOTONIC   n={n_iso:4d} ({dpop(n_iso)})  acc={acc_iso:.3f}")
        print(f"   PLATT      n={n_platt:4d} ({dpop(n_platt)})  acc={acc_platt:.3f}")
        print(f"   TEMPERATURE n={n_temp:4d} ({dpop(n_temp)})  acc={acc_temp:.3f}")
