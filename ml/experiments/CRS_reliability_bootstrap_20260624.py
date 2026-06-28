# [calibration-regime-scientist 2026-06-24] Reliability-at-extremes + day-block bootstrap wLow for PW5.
import pandas as pd, numpy as np, os
from sklearn.isotonic import IsotonicRegression
CACHE='ml/experiments/.cache'; YEARS=[2021,2022,2023,2024,2025,2026]; TICKERS=['SPY','QQQ','IWM']
rng=np.random.default_rng(42)
def load(head):
    fr=[]
    for y in YEARS:
        f=f'{CACHE}/wf_preds_{head}_{y}_honest.parquet'
        if os.path.exists(f):
            d=pd.read_parquet(f); d['year']=y; fr.append(d)
    return pd.concat(fr,ignore_index=True)

def dayblock_acc_cilow(days, correct, iters=1000):
    # day-clustered bootstrap of accuracy CI-low (resample unique days)
    uniq=np.array(sorted(set(days)))
    by={d:correct[days==d] for d in uniq}
    accs=[]
    for _ in range(iters):
        samp=rng.choice(uniq,size=len(uniq),replace=True)
        vals=np.concatenate([by[d] for d in samp])
        accs.append(vals.mean())
    return np.percentile(accs,5)

print("RELIABILITY AT THE EXTREMES — raw ensemble prob vs observed frequency (pooled WF, all years)")
print(f"{'head/tk':<12}{'bin':<14}{'n':>6}{'mean_prob':>11}{'obs_freq':>10}{'gap':>8}")
for head in ['early','late']:
    df=load(head)
    for tk in TICKERS:
        sub=df[df.ticker==tk]; p=sub.prob.values; y=sub.label.values.astype(int)
        for lo,hi,lab in [(0.75,1.01,'HIGH>=0.75'),(0.0,0.25,'LOW<=0.25')]:
            m=(p>=lo)&(p<hi) if lab.startswith('HIGH') else (p<=hi)&(p>=lo)
            if m.sum()==0: continue
            mp=p[m].mean()
            # for low bucket the "stated" up-prob is mp; observed up-freq = y mean
            obs=y[m].mean()
            print(f"{head+'/'+tk:<12}{lab:<14}{int(m.sum()):>6}{mp:>11.3f}{obs:>10.3f}{(obs-mp):>8.3f}")

print("\nDAY-BLOCK BOOTSTRAP wLow on the only ENLARGING cells (IWM late iso, IWM early iso):")
for head,tk in [('late','IWM'),('early','IWM')]:
    df=load(head); sub=df[df.ticker==tk].sort_values(['year','day']).reset_index(drop=True)
    cal=np.full(len(sub),np.nan)
    for Y in YEARS:
        te=sub.year==Y; tr=sub.year<Y
        if tr.sum()<50 or te.sum()==0: continue
        iso=IsotonicRegression(out_of_bounds='clip'); iso.fit(sub.prob.values[tr],sub.label.values[tr].astype(int))
        cal[te.values]=iso.predict(sub.prob.values[te])
    ok=~np.isnan(cal); pcal=cal[ok]; y=sub.label.values[ok].astype(int); days=sub.day.values[ok]
    m=(pcal>=0.75)|(pcal<=0.25)
    pred=(pcal[m]>=0.5).astype(int); corr=(pred==y[m]).astype(float)
    acc=corr.mean(); wlow=dayblock_acc_cilow(days[m],corr)
    # raw baseline on same window
    praw=sub.prob.values[ok]; mr=(praw>=0.75)|(praw<=0.25)
    predr=(praw[mr]>=0.5).astype(int); corrr=(predr==y[mr]).astype(float)
    print(f"  {head}/{tk} ISO: n={int(m.sum())} acc={acc:.3f} wLow(5%)={wlow:.3f}  | raw n={int(mr.sum())} acc={corrr.mean():.3f}")
    print(f"     GREENLIGHT? pop>=+20% [{(m.sum()-mr.sum())/mr.sum()*100:+.1f}%]  acc>=0.80 [{acc>=0.80}]  wLow>=0.70 [{wlow>=0.70}]")
