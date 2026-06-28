# [ml-engineer 2026-06-19] Opening-range as POST-PREDICTION GATE (not a feature).
# VALIDATION ONLY. For each walk-forward fold, take the BASELINE high-conf predictions and
# split them by whether the 9:30-10:00 opening drive (sign of or_momentum) CONFIRMS the
# model's direction (prob>=0.75 -> expect drive up; prob<=0.25 -> expect drive down).
# Report: confirm-subset accuracy vs contradict-subset accuracy, and the population kept.
# This tests the research claim that high-conf errors cluster on contradicting-drive days.
import sys, os, json
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from sklearn.preprocessing import RobustScaler
import wf_v6_lib_20260619 as L
import wf_v6_samples_20260619 as S
import wf_v6_run_20260619 as RUN

TICKERS = ['SPY', 'QQQ', 'IWM']
YEARS = [2021, 2022, 2023, 2024, 2025]
HI, LO = 0.75, 0.25

daily = {}; hourly = {}; minute = {}
for t in TICKERS:
    daily[t] = L.get_daily(t, '2005-01-01', '2025-12-31')
    hourly[t] = L.get_hourly(t, '2005-01-01', '2025-12-31')
    minute[t] = L.load_minute(t, '2019-06-01', '2025-12-31')

print("=" * 100)
print("OPENING-RANGE CONFIRMATION GATE — applied to BASELINE high-conf EARLY predictions")
print("confirm = sign(or_momentum) agrees w/ predicted direction. Drive computed from 9:30-10:00 minute window.")
print("=" * 100)
print(f"{'Year':5} {'Tkr':4} {'HC_all':>16} {'HC_confirm':>18} {'HC_contradict':>18} {'kept%':>6} {'lift_pp':>8}")
print("-" * 100)

agg = {'all_c': [], 'all_n': [], 'conf_c': [], 'conf_n': [], 'cont_c': [], 'cont_n': []}
for Y in YEARS:
    for t in TICKERS:
        # rebuild fold WITH or features so we have or_momentum on test rows (feature set = baseline 29)
        tr, _ = S.build_samples(t, daily[t], hourly[t], minute[t], '2005-01-01', f'{Y-1}-12-31', with_or=True)
        te, _ = S.build_samples(t, daily[t], hourly[t], minute[t], f'{Y}-01-01', f'{Y}-12-31', with_or=True)
        last = tr['date'].max(); tr = tr[tr['date'] < last]
        # TRAIN on baseline 29 features only (the gate does NOT add features to the model)
        base_cols = [c for c in tr.columns if c not in
                     ['target_bullish', 'target_above_11am', 'date', 'or_momentum', 'or_position', 'or_breakout']]
        Xtr = tr[base_cols].replace([np.inf, -np.inf], 0).fillna(0).values
        ytr = tr['target_bullish'].values
        Xte = te[base_cols].replace([np.inf, -np.inf], 0).fillna(0).values
        yte = te['target_bullish'].values
        sc = RobustScaler(); Xtr_s = sc.fit_transform(Xtr); Xte_s = sc.transform(Xte)
        proba, _ = RUN.train_predict(Xtr_s, ytr, Xte_s)
        pred = (proba > 0.5).astype(int)
        hc = (proba >= HI) | (proba <= LO)
        or_mom = te['or_momentum'].values
        # predicted direction: 1 if prob>=HI (long), 0 if prob<=LO (short)
        pred_long = (proba >= HI)
        drive_up = (or_mom > 0)
        confirm = hc & ((pred_long & drive_up) | ((~pred_long) & (~drive_up)))
        contradict = hc & ~confirm & (or_mom != 0)
        c_all = (pred[hc] == yte[hc])
        c_conf = (pred[confirm] == yte[confirm])
        c_cont = (pred[contradict] == yte[contradict])
        kept = confirm.sum() / max(hc.sum(), 1) * 100
        lift = (c_conf.mean() - c_all.mean()) * 100 if confirm.sum() else float('nan')
        print(f"{Y:5} {t:4} {c_all.mean()*100:6.1f}% n={hc.sum():4d} "
              f"{c_conf.mean()*100:6.1f}% n={confirm.sum():4d}   "
              f"{(c_cont.mean()*100 if contradict.sum() else float('nan')):6.1f}% n={contradict.sum():4d}   "
              f"{kept:5.1f} {lift:+7.1f}")
        agg['all_c'].append(c_all.sum()); agg['all_n'].append(hc.sum())
        agg['conf_c'].append(c_conf.sum()); agg['conf_n'].append(confirm.sum())
        agg['cont_c'].append(c_cont.sum()); agg['cont_n'].append(contradict.sum())

print("-" * 100)
A = lambda c, n: sum(c) / sum(n) * 100
print(f"\nPOOLED across all 15 folds:")
print(f"  HC all        : {A(agg['all_c'], agg['all_n']):.1f}%  (n={sum(agg['all_n'])})")
print(f"  HC + confirm  : {A(agg['conf_c'], agg['conf_n']):.1f}%  (n={sum(agg['conf_n'])}, "
      f"kept {sum(agg['conf_n'])/sum(agg['all_n'])*100:.0f}% of bucket)")
print(f"  HC contradict : {A(agg['cont_c'], agg['cont_n']):.1f}%  (n={sum(agg['cont_n'])})")
print(f"  GATE LIFT (confirm − all): {A(agg['conf_c'], agg['conf_n']) - A(agg['all_c'], agg['all_n']):+.1f} pp")
print(f"  confirm − contradict spread: {A(agg['conf_c'], agg['conf_n']) - A(agg['cont_c'], agg['cont_n']):+.1f} pp")
