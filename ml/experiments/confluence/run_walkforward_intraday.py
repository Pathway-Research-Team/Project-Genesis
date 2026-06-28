"""Intraday (hourly) walk-forward confluence search — same rigorous anti-overfit test as the daily one,
on hourly RTH bars for SPY/QQQ/IWM (2019-2026). A setup must clear the win + profit bar in EVERY fold.
"""
import os, sys, itertools
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import engine as E
import intraday_engine as IE

ART = os.path.join(os.path.dirname(__file__), '..', 'artifacts')

FOLDS = [('F1_19-20', 2019, 2020), ('F2_21-22', 2021, 2022),
         ('F3_23-24', 2023, 2024), ('F4_25-26', 2025, 2026)]

# hourly brackets: H in HOURLY bars; tp/sl in hourly-ATR units
CONFIGS = [
    ('long', 0.5, 2.0, 8), ('long', 0.5, 2.0, 12), ('long', 0.5, 1.5, 8),
    ('long', 0.75, 2.0, 12), ('long', 1.0, 2.0, 12),
    ('short', 0.5, 2.0, 8), ('short', 0.5, 2.0, 12), ('short', 0.5, 1.5, 8),
]

FOLD_WIN_MIN = 0.78
FOLD_N_MIN = 50
FOLD_EXP_MIN = 0.0
PRED_N_MIN = 150
MAX_LEVEL = 3

print("Loading hourly data ...", flush=True)
data = IE.load_all_hourly()
for tk in IE.TICKERS:
    h, _ = data[tk]
    print(f"  {tk}: {len(h)} hourly bars {h.index.min().date()}..{h.index.max().date()}", flush=True)


def pooled(direction, tp, sl, H):
    nets, wins, years, plist, names = [], [], [], [], None
    for tk in IE.TICKERS:
        h, ind = data[tk]
        net, win = E.label_forward(h, direction, tp, sl, H)
        P = E.build_predicates(ind, h)
        if names is None:
            names = list(P.keys())
        valid = ~np.isnan(net)
        yr = pd.to_datetime(h.index).year.values.astype(float); yr[~valid] = np.nan
        nets.append(net); wins.append(win.astype(float)); years.append(yr)
        plist.append(np.vstack([np.asarray(P[n]).astype(bool) for n in names]))
    return (np.concatenate(nets), np.concatenate(wins), np.concatenate(years),
            np.concatenate(plist, axis=1), names)


def fold_stats(mask, net, win, year):
    out = []
    for _, y0, y1 in FOLDS:
        fm = mask & (year >= y0) & (year <= y1) & ~np.isnan(year)
        n = int(fm.sum())
        if n < FOLD_N_MIN:
            return None
        out.append((float(win[fm].mean()), n, float(net[fm].mean())))
    return out


survivors = []
for (direction, tp, sl, H) in CONFIGS:
    net, win, year, preds, names = pooled(direction, tp, sl, H)
    valid = ~np.isnan(net)
    keep = [i for i in range(len(names)) if (preds[i] & valid).sum() >= PRED_N_MIN]
    cfg = f"{direction} tp={tp} sl={sl} H={H}h"
    print(f"\n=== {cfg} (preds kept {len(keep)}, base_win {win[valid].mean():.1%}) ===", flush=True)

    def passes(mask):
        fs = fold_stats(mask, net, win, year)
        if fs is None:
            return None
        return fs if all(w >= FOLD_WIN_MIN and e > FOLD_EXP_MIN for (w, n, e) in fs) else None

    found = []
    for i in keep:
        fs = passes(preds[i])
        if fs:
            found.append((names[i], (i,), fs))
    if MAX_LEVEL >= 2:
        for i, j in itertools.combinations(keep, 2):
            m = preds[i] & preds[j]
            if (m & valid).sum() < 4 * FOLD_N_MIN:
                continue
            fs = passes(m)
            if fs:
                found.append((f"{names[i]} & {names[j]}", (i, j), fs))
    if MAX_LEVEL >= 3:
        base2 = [c[1] for c in found if len(c[1]) == 2]
        seen = set()
        for (i, j) in base2:
            for k in keep:
                if k in (i, j):
                    continue
                trip = tuple(sorted((i, j, k)))
                if trip in seen:
                    continue
                seen.add(trip)
                m = preds[i] & preds[j] & preds[k]
                if (m & valid).sum() < 4 * FOLD_N_MIN:
                    continue
                fs = passes(m)
                if fs:
                    found.append((f"{names[i]} & {names[j]} & {names[k]}", trip, fs))

    for nm, idx, fs in found:
        worst = min(w for (w, n, e) in fs)
        survivors.append({'cfg': cfg, 'combo': nm, 'worst_fold_win': worst,
                          'total_n': sum(n for (w, n, e) in fs),
                          **{FOLDS[k][0]: f"{fs[k][0]:.0%}/n{fs[k][1]}/e{fs[k][2]*100:+.2f}" for k in range(len(FOLDS))}})
    print(f"  survivors (all folds >=78% win & +exp & n>={FOLD_N_MIN}): {len(found)}", flush=True)

S = pd.DataFrame(survivors)
print("\n" + "=" * 100)
if len(S):
    S = S.sort_values('worst_fold_win', ascending=False)
    S.to_csv(f"{ART}/confluence_intraday_walkforward.csv", index=False)
    print(f"INTRADAY WALK-FORWARD SURVIVORS: {len(S)}")
    cols = ['cfg', 'combo', 'worst_fold_win', 'total_n'] + [f[0] for f in FOLDS]
    with pd.option_context('display.width', 240, 'display.max_colwidth', 55):
        print(S[cols].head(30).to_string(index=False))
else:
    print("ZERO intraday setups survive walk-forward across all folds.")
