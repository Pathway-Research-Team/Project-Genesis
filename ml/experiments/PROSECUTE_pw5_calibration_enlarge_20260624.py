# [edge-prosecutor 2026-06-24] PW5 re-validation: purged isotonic does NOT enlarge the extreme bucket at constant 80%.
# Reason: independent re-run of the architect's claim on the cached honest WF parquets, with day-block bootstrap CI.
# Revisit: stable unless a NEW (non-RF, non-compressed) probability source replaces V6.
"""
PROSECUTE PW5 — "recalibrate the extreme cutoff to enlarge the >=0.75 high-conf population while holding 80%."

Design (mirrors the production gate ml/promote_models.py:63-72):
  - EXTREME_HIGH=0.75 / EXTREME_LOW=0.25; bucket = prob>=0.75 OR prob<=0.25.
  - Bucket accuracy: pred_dir correct vs label inside the bucket.
  - Day-block bootstrap CI: BOOTSTRAP_ITERS=1000, seed=42, resample whole DAYS (clustered).
  - GATE floor: acc>=0.80, population>=30 calls (gate uses 30 DAYS; here one call/day so equal), CI-low>=0.70.

LEAK-FREE CALIBRATION (PW5's hard requirement):
  - For held-out year Y, the isotonic map is fit ONLY on years strictly < Y (prior OOF preds).
  - Never fit on the held-out or any later year. This is the only honest version of the proposal.

PRE-REGISTERED TRIGGERS:
  GREENLIGHT a ticker-head: calibrated bucket population rises >= +20% vs raw
                            AND calibrated bucket acc >= 0.80 AND calibrated CI-low >= 0.70.
  KILL: population enlarges but acc < 0.80, OR isotonic mostly pushes calls OUT (pop falls / flat),
        i.e. V6 already roughly honest at the extremes -> cutoff is the only accuracy lever.
"""
import sys, warnings
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
from sklearn.isotonic import IsotonicRegression

CACHE = 'ml/experiments/.cache'
YEARS = [2021, 2022, 2023, 2024, 2025, 2026]
TICKERS = ['SPY', 'QQQ', 'IWM']
EH, EL = 0.75, 0.25
ITERS, SEED = 1000, 42

def load(session):
    frames = []
    for y in YEARS:
        df = pd.read_parquet(f'{CACHE}/wf_preds_{session}_{y}_honest.parquet')
        df['year'] = y
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out['day'] = pd.to_datetime(out['day'])
    return out

def bucket_mask(prob):
    return (prob >= EH) | (prob <= EL)

def pred_from_prob(prob):
    # direction implied by calibrated prob (mirrors how serving would read the remapped scalar)
    return np.where(prob >= 0.5, 1, -1)

def block_boot_ci_low(days, correct):
    """Day-clustered bootstrap CI-low on bucket accuracy. days: array of day-ints; correct: 0/1."""
    rng = np.random.default_rng(SEED)
    uniq = np.unique(days)
    by_day = {d: correct[days == d] for d in uniq}
    accs = []
    for _ in range(ITERS):
        samp = rng.choice(uniq, size=len(uniq), replace=True)
        vals = np.concatenate([by_day[d] for d in samp])
        if len(vals):
            accs.append(vals.mean())
    return float(np.percentile(accs, 5)) if accs else float('nan')

def eval_bucket(sub):
    """sub: rows already restricted to one ticker-year. Returns dict for RAW and CAL."""
    res = {}
    for tag, probcol, predcol in [('raw', 'prob', 'pred_dir'), ('cal', 'prob_cal', 'pred_cal')]:
        m = bucket_mask(sub[probcol].values)
        n = int(m.sum())
        if n == 0:
            res[tag] = dict(pop=0, acc=float('nan'), cilow=float('nan'))
            continue
        correct = (sub[predcol].values[m] == np.where(sub['label'].values[m] == 1, 1, -1)).astype(int)
        days = sub['day'].values.astype('datetime64[D]').astype(int)[m]
        acc = correct.mean()
        cilow = block_boot_ci_low(days, correct)
        res[tag] = dict(pop=n, acc=float(acc), cilow=cilow)
    return res

def run(session):
    df = load(session)
    print(f"\n{'='*92}\nSESSION = {session.upper()}   (purged isotonic fit on prior-years OOF only; held-out year never seen)\n{'='*92}")
    print(f"{'tk':<4}{'year':<6}{'rawPop':>7}{'rawAcc':>8}{'rawLow':>8}  | {'calPop':>7}{'calAcc':>8}{'calLow':>8}  {'dPop%':>8}  GL?")
    agg = {tk: {'rawPop':0,'calPop':0,'rawC':[], 'calC':[], 'rawD':[], 'calD':[]} for tk in TICKERS}
    greenlights = 0
    for tk in TICKERS:
        for y in YEARS:
            prior = df[(df.ticker == tk) & (df.year < y)]
            cur = df[(df.ticker == tk) & (df.year == y)].copy()
            if len(cur) == 0:
                continue
            if len(prior) < 50:
                # not enough prior OOF to fit a calibrator -> skip (2021 has no prior)
                cur['prob_cal'] = cur['prob']
            else:
                iso = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0)
                iso.fit(prior['prob'].values, prior['label'].values)
                cur['prob_cal'] = iso.predict(cur['prob'].values)
            cur['pred_cal'] = pred_from_prob(cur['prob_cal'].values)
            r = eval_bucket(cur)
            if len(prior) < 50:
                continue  # don't score the year with no calibrator
            dpop = (r['cal']['pop'] - r['raw']['pop']) / r['raw']['pop'] * 100 if r['raw']['pop'] else float('nan')
            gl = (np.isfinite(dpop) and dpop >= 20.0
                  and np.isfinite(r['cal']['acc']) and r['cal']['acc'] >= 0.80
                  and np.isfinite(r['cal']['cilow']) and r['cal']['cilow'] >= 0.70)
            greenlights += int(gl)
            print(f"{tk:<4}{y:<6}{r['raw']['pop']:>7}{r['raw']['acc']:>8.3f}{r['raw']['cilow']:>8.3f}  | "
                  f"{r['cal']['pop']:>7}{r['cal']['acc']:>8.3f}{r['cal']['cilow']:>8.3f}  {dpop:>7.1f}%  {'GL' if gl else '.'}")
            # accumulate for pooled view
            mr = bucket_mask(cur['prob'].values); mc = bucket_mask(cur['prob_cal'].values)
            agg[tk]['rawPop'] += int(mr.sum()); agg[tk]['calPop'] += int(mc.sum())
            agg[tk]['rawC'].append((cur['pred_dir'].values[mr] == np.where(cur['label'].values[mr]==1,1,-1)).astype(int))
            agg[tk]['calC'].append((cur['pred_cal'].values[mc] == np.where(cur['label'].values[mc]==1,1,-1)).astype(int))
            agg[tk]['rawD'].append(cur['day'].values.astype('datetime64[D]').astype(int)[mr])
            agg[tk]['calD'].append(cur['day'].values.astype('datetime64[D]').astype(int)[mc])
    print(f"\n--- POOLED across calibrated held-out years (2022-2026), {session} ---")
    print(f"{'tk':<4}{'rawPop':>7}{'rawAcc':>8}{'rawLow':>8}  | {'calPop':>7}{'calAcc':>8}{'calLow':>8}  {'dPop%':>8}")
    for tk in TICKERS:
        a = agg[tk]
        rc = np.concatenate(a['rawC']) if a['rawC'] else np.array([])
        cc = np.concatenate(a['calC']) if a['calC'] else np.array([])
        rd = np.concatenate(a['rawD']) if a['rawD'] else np.array([])
        cd = np.concatenate(a['calD']) if a['calD'] else np.array([])
        racc = rc.mean() if len(rc) else float('nan'); cacc = cc.mean() if len(cc) else float('nan')
        rlow = block_boot_ci_low(rd, rc) if len(rc) else float('nan')
        clow = block_boot_ci_low(cd, cc) if len(cc) else float('nan')
        dpop = (a['calPop']-a['rawPop'])/a['rawPop']*100 if a['rawPop'] else float('nan')
        print(f"{tk:<4}{a['rawPop']:>7}{racc:>8.3f}{rlow:>8.3f}  | {a['calPop']:>7}{cacc:>8.3f}{clow:>8.3f}  {dpop:>7.1f}%")
    return greenlights

if __name__ == '__main__':
    g = 0
    for s in ['early', 'late']:
        g += run(s)
    print(f"\n{'#'*92}")
    print(f"PRE-REGISTERED VERDICT: total ticker-head GREENLIGHTS (pop>=+20% AND acc>=0.80 AND CIlow>=0.70) = {g}")
    print("If 0 -> KILL / CERTIFIED NULL: purged isotonic does not enlarge the bucket at constant 80%.")
    print(f"{'#'*92}")
