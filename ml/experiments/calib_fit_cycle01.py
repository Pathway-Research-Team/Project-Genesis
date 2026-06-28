# [calibration-regime-scientist 2026-06-15] Throwaway: ECE + temperature/isotonic fit-on-past, apply-to-holdout
# Reason: quantify miscalibration honestly and test whether a parity-safe calibrator enlarges >=0.75 pop while holding 0.80
import json, numpy as np
from scipy.optimize import minimize_scalar
from sklearn.isotonic import IsotonicRegression

d = json.load(open('/Users/caylanwilcox/code/Project-Genesis/ml/experiments/artifacts/calib_movesize_cycle01.json'))

def ece(probs, labels, nbins=10):
    probs=np.array(probs); labels=np.array(labels); n=len(probs)
    edges=np.linspace(0,1,nbins+1); tot=0
    for lo,hi in zip(edges[:-1],edges[1:]):
        m=(probs>=lo)&(probs<hi)
        if m.sum()==0: continue
        conf=probs[m].mean(); acc=labels[m].mean()
        tot+=(m.sum()/n)*abs(conf-acc)
    return tot

def temp_scale(probs, T):
    # logit -> /T -> sigmoid
    p=np.clip(np.array(probs),1e-6,1-1e-6)
    z=np.log(p/(1-p))/T
    return 1/(1+np.exp(-z))

def fit_temp(probs, labels):
    p=np.clip(np.array(probs),1e-6,1-1e-6); y=np.array(labels)
    def nll(T):
        q=temp_scale(p,T); q=np.clip(q,1e-9,1-1e-9)
        return -np.mean(y*np.log(q)+(1-y)*np.log(1-q))
    r=minimize_scalar(nll,bounds=(0.2,5.0),method='bounded')
    return r.x

print(f"{'unit':12s} {'ECE_raw':>8s} {'T*':>6s} {'note'}")
for t in ['SPY','QQQ','IWM']:
    for s in ['early','late']:
        r=d[t][s]
        if not r: continue
        probs=[x['prob'] for x in r]; labels=[x['label'] for x in r]
        e=ece(probs,labels)
        # honest fit: split holdout into first-half (fit) / second-half (apply) as a proxy
        # (real deployment fits on TRAIN folds; here we only have holdout, so this is a sniff test)
        n=len(probs); k=n//2
        T=fit_temp(probs[:k],labels[:k])
        print(f"{t}-{s:6s} {e:8.4f} {T:6.3f}  (T>1 => raw OVER-confident; T<1 => UNDER-confident)")

# Direction of miscalibration in the traded extreme region specifically
print("\nExtreme-region (>=0.75 UP) observed-vs-stated, pooled per unit:")
for t in ['SPY','QQQ','IWM']:
    for s in ['early','late']:
        r=d[t][s]
        if not r: continue
        probs=np.array([x['prob'] for x in r]); labels=np.array([x['label'] for x in r])
        up=probs>=0.75
        if up.sum():
            print(f"  {t}-{s:6s} UP>=0.75: n={int(up.sum())} stated_mean={probs[up].mean():.3f} observed={labels[up].mean():.3f} gap={labels[up].mean()-probs[up].mean():+.3f}")
        dn=probs<=0.25
        if dn.sum():
            print(f"  {t}-{s:6s} DN<=0.25: n={int(dn.sum())} stated_mean={probs[dn].mean():.3f} observed_DOWN={(1-labels[dn]).mean():.3f}")
