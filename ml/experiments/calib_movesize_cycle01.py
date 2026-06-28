# [calibration-regime-scientist 2026-06-15] Throwaway holdout reliability + conditional move-size analysis
# Reason: reproduce V6 extreme-bucket probs offline and measure |move| | correct/wrong per bucket
# Revisit: re-run if models retrain or cache window changes
import sys, pickle, json
import numpy as np
import pandas as pd
sys.path.insert(0, '/Users/caylanwilcox/code/Project-Genesis/ml')
sys.path.insert(0, '/Users/caylanwilcox/code/Project-Genesis/ml/server')
from server.v6.features import build_v6_features

CACHE = '/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache'
TEST_START = pd.Timestamp('2026-01-01').date()
TEST_END = pd.Timestamp('2026-06-10').date()
DECISION_HOURS = {'early': 10, 'late': 14}

def load_min(ticker):
    # widest cache covering 2019->2026 for QQQ/IWM, 2025->2026 for SPY
    import glob, os
    cands = glob.glob(f'{CACHE}/min_{ticker}_*2026-06-10.parquet')
    # prefer the one starting earliest
    cands.sort(key=lambda p: os.path.basename(p))
    path = cands[0]
    df = pd.read_parquet(path)
    return df, path

def to_hourly_bars(day_min):
    # day_min: minute df for one day, regular session 09:30-16:00 ET, tz-aware
    out = []
    for hour, grp in day_min.groupby(day_min.index.hour):
        if grp.empty: continue
        out.append({'o': float(grp['Open'].iloc[0]), 'h': float(grp['High'].max()),
                    'l': float(grp['Low'].min()), 'c': float(grp['Close'].iloc[-1]),
                    'v': float(grp['Volume'].sum()),
                    't': int(grp.index[0].tz_convert('UTC').value//10**6), 'hour': int(hour)})
    return sorted(out, key=lambda b: b['hour'])

def ensemble_prob(model, scaler, models, weights, feat_dict, feature_cols):
    X = np.array([[feat_dict.get(c, 0) for c in feature_cols]])
    X = np.nan_to_num(X, nan=0, posinf=0, neginf=0)
    Xs = scaler.transform(X)
    p = 0.0
    for name, m in models.items():
        p += m.predict_proba(Xs)[0][1] * weights[name]
    return float(p)

def run_ticker(ticker):
    md = pickle.load(open(f'/Users/caylanwilcox/code/Project-Genesis/ml/v6_models/{ticker.lower()}_intraday_v6.pkl','rb'))
    fcols = md['feature_cols']
    dfmin, path = load_min(ticker)
    reg = dfmin.between_time('09:30','16:00')
    # daily bars from minute (regular session) — official open = first 09:30 bar open
    daily = []
    for d, grp in reg.groupby(reg.index.date):
        daily.append({'date': d, 'o': float(grp['Open'].iloc[0]), 'h': float(grp['High'].max()),
                      'l': float(grp['Low'].min()), 'c': float(grp['Close'].iloc[-1]),
                      'v': float(grp['Volume'].sum()),
                      't': int(pd.Timestamp(d).value//10**6)})
    daily.sort(key=lambda b: b['date'])
    daily_dates = [b['date'] for b in daily]
    didx = {d:i for i,d in enumerate(daily_dates)}

    records = {'early':[], 'late':[]}
    for d, grp in reg.groupby(reg.index.date):
        if d < TEST_START or d > TEST_END: continue
        if d not in didx: continue
        i = didx[d]
        if i < 10: continue
        day_daily = daily[i]
        today_open = day_daily['o']
        today_close = day_daily['c']
        label = 1 if today_close > today_open else 0
        # 11am reference (close of 11:00 hour) for target B move
        eleven = grp[grp.index.hour==11]
        price_11am = float(eleven['Close'].iloc[-1]) if len(eleven) else None
        hbars_all = to_hourly_bars(grp)
        history = [daily[k] for k in range(i)]
        for session, dec_hour in DECISION_HOURS.items():
            bars = [b for b in hbars_all if b['hour'] <= dec_hour]
            if not bars: continue
            today_partial = {'o': today_open,
                             'h': max(today_open, max(b['h'] for b in bars)),
                             'l': min(today_open, min(b['l'] for b in bars)),
                             'c': bars[-1]['c'], 'v': sum(b['v'] for b in bars),
                             't': day_daily['t']}
            daily_asof = history + [today_partial]
            res = build_v6_features(bars, daily_asof, today_open, dec_hour)
            if res is None: continue
            feats = res[0]
            if session == 'early':
                prob = ensemble_prob(md, md['scaler_early'], md['models_early'], md['weights_early'], feats, fcols)
                ref = today_open
                lbl = 1 if today_close > today_open else 0
            else:
                prob = ensemble_prob(md, md['scaler_late'], md['models_late_a'], md['weights_late_a'], feats, fcols)
                ref = today_open  # Target A = close vs open (matches promote_models label)
                lbl = 1 if today_close > today_open else 0
            move_pct = (today_close - ref)/ref  # signed close-vs-reference move
            records[session].append({'day':str(d),'prob':prob,'label':lbl,
                                     'move_pct':move_pct,'abs_move':abs(move_pct)})
    return records, path

def reliability(probs, labels, edges):
    out=[]
    probs=np.array(probs); labels=np.array(labels)
    for lo,hi in zip(edges[:-1],edges[1:]):
        m=(probs>=lo)&(probs<hi)
        if m.sum()==0: out.append((lo,hi,0,None)); continue
        out.append((lo,hi,int(m.sum()),float(labels[m].mean())))
    return out

ALL={}
for t in ['SPY','QQQ','IWM']:
    rec, path = run_ticker(t)
    ALL[t]=rec
    print(f"\n===== {t}  (cache {path.split('/')[-1]}) =====")
    for sess in ['early','late']:
        r=rec[sess]
        if not r: print(f"  {sess}: NO RECORDS"); continue
        probs=np.array([x['prob'] for x in r]); labels=np.array([x['label'] for x in r])
        # extreme bucket
        em=(probs>=0.75)|(probs<=0.25)
        epreds=(probs[em]>=0.75).astype(int); elab=labels[em]
        eacc=(epreds==elab).mean() if em.sum() else None
        pop=len(set(x['day'] for x,keep in zip(r,em) if keep))
        print(f"  {sess}: n={len(r)} extreme_n={int(em.sum())} pop_days={pop} extreme_acc={eacc:.3f}" if eacc is not None else f"  {sess}: no extreme")
        # conditional move size on extreme bucket
        if em.sum():
            ex=[x for x,keep in zip(r,em) if keep]
            corr=[x['abs_move'] for x,p,l in zip(ex,epreds,elab) if p==l]
            wrong=[x['abs_move'] for x,p,l in zip(ex,epreds,elab) if p!=l]
            def q(a,p): return float(np.percentile(a,p)) if a else None
            print(f"    |move| CORRECT (n={len(corr)}): med={q(corr,50)*100:.3f}% p25={q(corr,25)*100:.3f}% p75={q(corr,75)*100:.3f}% mean={np.mean(corr)*100:.3f}%")
            if wrong:
                print(f"    |move| WRONG   (n={len(wrong)}): med={q(wrong,50)*100:.3f}% p25={q(wrong,25)*100:.3f}% p75={q(wrong,75)*100:.3f}% mean={np.mean(wrong)*100:.3f}%")
        # reliability across full prob range
        rel=reliability(probs,labels,[0,0.25,0.5,0.6,0.7,0.75,0.8,0.85,0.9,1.01])
        print("    reliability [lo,hi) n obs_freq:")
        for lo,hi,n,f in rel:
            if n>0: print(f"      [{lo:.2f},{hi:.2f}) n={n:4d} obs={f:.3f}")

# cutoff sweep on extreme accuracy/population for LATE buckets
print("\n===== CUTOFF SWEEP (UP-side, prob>=c) per ticker/session =====")
for t in ['SPY','QQQ','IWM']:
    for sess in ['early','late']:
        r=ALL[t][sess]
        if not r: continue
        probs=np.array([x['prob'] for x in r]); labels=np.array([x['label'] for x in r])
        days=[x['day'] for x in r]
        line=[f"{t}-{sess}"]
        for c in [0.70,0.75,0.80,0.85,0.90]:
            m=(probs>=c)|(probs<=(1-c))
            if m.sum()==0: line.append(f"c={c}:pop0"); continue
            pr=(probs[m]>=0.5).astype(int); la=labels[m]
            acc=(pr==la).mean()
            pop=len(set(d for d,k in zip(days,m) if k))
            line.append(f"c={c:.2f}:acc={acc:.3f}/pop={pop}")
        print("  "+" | ".join(line))

json.dump({t:{s:ALL[t][s] for s in ALL[t]} for t in ALL}, open('/Users/caylanwilcox/code/Project-Genesis/ml/experiments/artifacts/calib_movesize_cycle01.json','w'), default=str)
print("\nwrote artifacts/calib_movesize_cycle01.json")
