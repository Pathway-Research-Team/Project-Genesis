"""Walk-forward confluence search — the rigorous anti-overfit / anti-regime-luck test.

A setup must clear the win-rate bar AND be profitable in EVERY time fold (folds span the 2018 correction,
2020 crash, 2022 bear, 2024-26), not just the lucky 2026 window. This is what separates a genuine
persistent edge from a multiple-testing artifact. Selection uses ALL folds; nothing is held magic — a
setup that survives every fold is, by construction, regime-robust.

Reports survivors ranked by their WORST-fold win rate (the honest floor).
"""
import os, sys, itertools
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import engine as E

ART = os.path.join(os.path.dirname(__file__), '..', 'artifacts')

# folds chosen to each contain a distinct regime mix
FOLDS = [('F1_11-16', 2011, 2016), ('F2_17-20', 2017, 2020),
         ('F3_21-23', 2021, 2023), ('F4_24-26', 2024, 2026)]

CONFIGS = [
    ('long', 0.5, 1.5, 5), ('long', 0.5, 2.0, 10), ('long', 0.75, 1.5, 7),
    ('long', 1.0, 1.5, 10), ('long', 1.0, 2.0, 10),
    ('short', 0.5, 1.5, 5), ('short', 0.5, 2.0, 10), ('short', 0.75, 1.5, 7),
]

FOLD_WIN_MIN = 0.78     # every fold must clear this
FOLD_N_MIN = 30         # every fold must have this many trades
FOLD_EXP_MIN = 0.0      # every fold must be net-profitable
PRED_N_MIN = 80
MAX_LEVEL = 3

print(f"Loading data ...", flush=True)
data = E.load_all()


def pooled(direction, tp, sl, H):
    nets, wins, years, plist, names = [], [], [], [], None
    for tk in E.TICKERS:
        df, ind = data[tk]
        net, win = E.label_forward(df, direction, tp, sl, H)
        P = E.build_predicates(ind, df)
        if names is None:
            names = list(P.keys())
        valid = ~np.isnan(net)
        yr = pd.to_datetime(df.index).year.values.astype(float); yr[~valid] = np.nan
        nets.append(net); wins.append(win.astype(float)); years.append(yr)
        plist.append(np.vstack([np.asarray(P[n]).astype(bool) for n in names]))
    return (np.concatenate(nets), np.concatenate(wins), np.concatenate(years),
            np.concatenate(plist, axis=1), names)


def fold_stats(mask, net, win, year):
    """Return list of (win, n, exp) per fold; None if any fold has < FOLD_N_MIN."""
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
    npred = len(names)
    keep = [i for i in range(npred) if (preds[i] & valid).sum() >= PRED_N_MIN]
    cfg = f"{direction} tp={tp} sl={sl} H={H}"
    print(f"\n=== {cfg} (preds kept {len(keep)}) ===", flush=True)

    def passes(mask):
        fs = fold_stats(mask, net, win, year)
        if fs is None:
            return None
        if all(w >= FOLD_WIN_MIN and e > FOLD_EXP_MIN for (w, n, e) in fs):
            return fs
        return None

    found = []
    # level 1
    for i in keep:
        fs = passes(preds[i])
        if fs:
            found.append((names[i], (i,), fs))
    # level 2
    if MAX_LEVEL >= 2:
        for i, j in itertools.combinations(keep, 2):
            m = preds[i] & preds[j]
            if (m & valid).sum() < 4 * FOLD_N_MIN:
                continue
            fs = passes(m)
            if fs:
                found.append((f"{names[i]} & {names[j]}", (i, j), fs))
    # level 3 — extend surviving level-2 combos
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
        tot_n = sum(n for (w, n, e) in fs)
        survivors.append({'cfg': cfg, 'combo': nm, 'worst_fold_win': worst, 'total_n': tot_n,
                          **{FOLDS[k][0]: f"{fs[k][0]:.0%}/n{fs[k][1]}/e{fs[k][2]*100:+.2f}" for k in range(len(FOLDS))}})
    print(f"  survivors (all {len(FOLDS)} folds >=78% win & +exp & n>={FOLD_N_MIN}): {len(found)}", flush=True)

S = pd.DataFrame(survivors)
print("\n" + "=" * 100)
if len(S):
    S = S.sort_values('worst_fold_win', ascending=False)
    S.to_csv(f"{ART}/confluence_walkforward.csv", index=False)
    print(f"TOTAL WALK-FORWARD SURVIVORS: {len(S)}  (every fold >=78% win, profitable, n>=30)")
    print("Top 30 by worst-fold win rate (the honest floor):")
    cols = ['cfg', 'combo', 'worst_fold_win', 'total_n'] + [f[0] for f in FOLDS]
    with pd.option_context('display.width', 240, 'display.max_colwidth', 60):
        print(S[cols].head(30).to_string(index=False))
else:
    print("ZERO setups survive walk-forward (no confluence holds >=78% win + profit across ALL regime folds).")
    print("=> Confirms: no daily indicator-confluence has a genuine, regime-stable high-win edge.")
