# [live-replication-analyst 2026-06-24] PW5 calibration bucket-enlarge re-validation (throwaway, imported by nothing)
# Reason: do not trust the architect's pop/acc numbers — reproduce the purged-WF isotonic calibration myself.
# Revisit: stable; cached-parquet experiment, no new pull.
#
# Question: does purged walk-forward isotonic calibration ENLARGE the >=0.75/<=0.25 extreme-bucket
# population while HOLDING extreme-bucket accuracy >=0.80? GREENLIGHT bar = pop >=+20% AND acc>=0.80
# AND day-block-bootstrap wLow >=0.70 on >=2/3 tickers per head.
#
# LEAK GUARD: calibrator is fit ONLY on prior-years OOF predictions (years < holdout year), then
# applied to the held-out year. NEVER fit on the year it scores. This mirrors a self-describing pickle.
import pandas as pd, numpy as np, glob, re
from sklearn.isotonic import IsotonicRegression

LO, HI = 0.25, 0.75
RNG = np.random.default_rng(13)

def load(head):
    fs = sorted(glob.glob(f'ml/experiments/.cache/wf_preds_{head}_*_honest.parquet'))
    out = {}
    for f in fs:
        yr = int(re.search(r'_(\d{4})_honest', f).group(1))
        d = pd.read_parquet(f)
        d['year'] = yr
        out[yr] = d
    return out

def bucket_mask(p):
    return (p >= HI) | (p <= LO)

def acc_in_bucket(p, label):
    # extreme-bucket accuracy: pred LONG if p>=HI, SHORT if p<=LO; correct if matches label (1=up,0=down)
    m = bucket_mask(p)
    if m.sum() == 0:
        return np.nan, 0, np.array([])
    pred_up = (p[m] >= HI).astype(int)
    correct = (pred_up == label[m].astype(int)).astype(int)
    return correct.mean(), int(m.sum()), correct

def dayblock_ci(days_in_bucket, correct, n_boot=2000):
    # day-block bootstrap: resample DISTINCT days with replacement (autocorr-honest), recompute acc.
    if len(correct) == 0:
        return (np.nan, np.nan)
    df = pd.DataFrame({'day': days_in_bucket, 'c': correct})
    grp = df.groupby('day')['c'].apply(list)
    udays = grp.index.to_numpy()
    accs = []
    for _ in range(n_boot):
        samp = RNG.choice(len(udays), size=len(udays), replace=True)
        vals = np.concatenate([grp.iloc[i] for i in samp])
        accs.append(vals.mean())
    return (float(np.percentile(accs, 2.5)), float(np.percentile(accs, 97.5)))

def run(head):
    data = load(head)
    years = sorted(data.keys())
    rows = []
    for ticker in ['SPY','QQQ','IWM']:
        # accumulate raw and calibrated over all held-out years (purged: fit on prior years only)
        raw_p, raw_l, raw_day = [], [], []
        cal_p, cal_l, cal_day = [], [], []
        for hy in years:
            train_years = [y for y in years if y < hy]
            if not train_years:
                continue  # earliest year has no prior fold -> cannot calibrate honestly, skip from BOTH
            tr = pd.concat([data[y] for y in train_years])
            tr = tr[tr.ticker == ticker]
            te = data[hy][data[hy].ticker == ticker]
            if len(tr) < 30 or len(te) == 0:
                continue
            iso = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0)
            iso.fit(tr['prob'].to_numpy(), tr['label'].to_numpy())
            te_cal = iso.predict(te['prob'].to_numpy())
            raw_p.append(te['prob'].to_numpy()); raw_l.append(te['label'].to_numpy()); raw_day.append(te['day'].to_numpy())
            cal_p.append(te_cal); cal_l.append(te['label'].to_numpy()); cal_day.append(te['day'].to_numpy())
        if not raw_p:
            continue
        rp = np.concatenate(raw_p); rl = np.concatenate(raw_l); rd = np.concatenate(raw_day)
        cp = np.concatenate(cal_p); cl = np.concatenate(cal_l); cd = np.concatenate(cal_day)
        ra, rn, rc = acc_in_bucket(rp, rl)
        ca, cn, cc = acc_in_bucket(cp, cl)
        rdays = rd[bucket_mask(rp)]; cdays = cd[bucket_mask(cp)]
        clo, chi = dayblock_ci(cdays, cc)
        pop_delta = (cn - rn) / rn * 100 if rn else np.nan
        green = (pop_delta >= 20) and (ca >= 0.80) and (clo >= 0.70)
        rows.append(dict(head=head, ticker=ticker, raw_pop=rn, raw_acc=round(ra,3),
                         cal_pop=cn, cal_acc=round(ca,3), pop_delta_pct=round(pop_delta,1),
                         cal_wLow=round(clo,3) if not np.isnan(clo) else None,
                         cal_wHigh=round(chi,3) if not np.isnan(chi) else None,
                         GREENLIGHT=green))
    return rows

all_rows = []
for head in ['early','late']:
    all_rows += run(head)
out = pd.DataFrame(all_rows)
pd.set_option('display.width', 200)
print(out.to_string(index=False))
print()
print('GREENLIGHT bar: pop_delta>=+20% AND cal_acc>=0.80 AND cal_wLow>=0.70')
print('Heads x tickers hitting GREENLIGHT:', int(out['GREENLIGHT'].sum()), 'of', len(out))
