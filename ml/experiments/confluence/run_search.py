"""Run the confluence search over a grid of bracket configs. Selection on TRAIN pooled across
SPY+QQQ+IWM; held-out 2026 only confirms. Reports setups clearing >=80% held-out with guardrails.

Usage: python run_search.py [max_level]   (max_level default 3)
"""
import os, sys, itertools, json
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import engine as E

MAX_LEVEL = int(sys.argv[1]) if len(sys.argv) > 1 else 3
ART = os.path.join(os.path.dirname(__file__), '..', 'artifacts')
os.makedirs(ART, exist_ok=True)

# (direction, tp_atr, sl_atr, horizon)
CONFIGS = [
    ('long', 0.5, 1.5, 5), ('long', 0.5, 2.0, 10), ('long', 0.75, 1.5, 7),
    ('long', 1.0, 1.0, 5), ('long', 1.0, 1.5, 10), ('long', 1.0, 2.0, 10),
    ('long', 1.5, 1.0, 10),
    ('short', 0.5, 1.5, 5), ('short', 0.5, 2.0, 10), ('short', 0.75, 1.5, 7),
    ('short', 1.0, 1.0, 5), ('short', 1.0, 1.5, 10),
]

# guardrails
TRAIN_WIN_MIN = 0.78
TRAIN_N_MIN = 150
TEST_WIN_MIN = 0.80
TEST_N_MIN = 25
TRAIN_EXP_MIN = 0.0     # positive expectancy required
PRED_N_MIN = 80         # a predicate must fire enough on train to be worth combining

print(f"Loading daily data + indicators for {E.TICKERS} ...", flush=True)
data = E.load_all()
for tk in E.TICKERS:
    df, ind = data[tk]
    print(f"  {tk}: {len(df)} daily bars  {df.index.min().date()}..{df.index.max().date()}", flush=True)


def pooled_arrays(direction, tp, sl, H):
    nets, wins, istr, iste, preds_list, names = [], [], [], [], [], None
    for tk in E.TICKERS:
        df, ind = data[tk]
        net, win = E.label_forward(df, direction, tp, sl, H)
        P = E.build_predicates(ind, df)
        if names is None:
            names = list(P.keys())
        valid = ~np.isnan(net)
        dt = pd.to_datetime(df.index)
        tr = np.asarray(dt <= pd.Timestamp(E.TRAIN_END)) & valid
        te = np.asarray((dt >= pd.Timestamp(E.TEST_START)) & (dt <= pd.Timestamp(E.TEST_END))) & valid
        nets.append(net); wins.append(win.astype(float)); istr.append(tr); iste.append(te)
        preds_list.append(np.vstack([P[n] for n in names]))  # (n_preds, n_bars)
    net = np.concatenate(nets); win = np.concatenate(wins)
    tr = np.concatenate(istr); te = np.concatenate(iste)
    preds = np.concatenate(preds_list, axis=1)  # (n_preds, total_bars)
    return net, win, tr, te, preds, names


def evaluate(mask, net, win, tr, te):
    trm = mask & tr; tem = mask & te
    ntr = int(trm.sum()); nte = int(tem.sum())
    if ntr == 0:
        return None
    return {
        'train_n': ntr, 'train_win': float(win[trm].mean()), 'train_exp': float(net[trm].mean()),
        'test_n': nte, 'test_win': float(win[tem].mean()) if nte else float('nan'),
        'test_exp': float(net[tem].mean()) if nte else float('nan'),
    }


all_hits = []
for (direction, tp, sl, H) in CONFIGS:
    net, win, tr, te, preds, names = pooled_arrays(direction, tp, sl, H)
    base_tr = float(win[tr].mean()); base_te = float(win[te].mean())
    npred = len(names)
    cfg = f"{direction} tp={tp} sl={sl} H={H}"
    print(f"\n=== CONFIG {cfg} | base train_win={base_tr:.1%} (n={int(tr.sum())}) "
          f"test_win={base_te:.1%} (n={int(te.sum())}) ===", flush=True)

    # prune predicates by train firing count
    keep = [i for i in range(npred) if (preds[i] & tr).sum() >= PRED_N_MIN]
    hits = []

    # level 1
    for i in keep:
        m = preds[i]
        r = evaluate(m, net, win, tr, te)
        if r and r['train_win'] >= TRAIN_WIN_MIN and r['train_n'] >= TRAIN_N_MIN and r['train_exp'] > TRAIN_EXP_MIN:
            r.update({'cfg': cfg, 'preds': names[i], 'level': 1, 'base_te': base_te})
            hits.append(r)
    # level 2
    if MAX_LEVEL >= 2:
        for i, j in itertools.combinations(keep, 2):
            m = preds[i] & preds[j]
            if (m & tr).sum() < TRAIN_N_MIN:
                continue
            r = evaluate(m, net, win, tr, te)
            if r and r['train_win'] >= TRAIN_WIN_MIN and r['train_exp'] > TRAIN_EXP_MIN:
                r.update({'cfg': cfg, 'preds': f"{names[i]} & {names[j]}", 'level': 2, 'base_te': base_te})
                hits.append(r)
    # level 3 — beam: only extend level-2 combos that already look strong on train
    if MAX_LEVEL >= 3:
        strong2 = [(names.index(h['preds'].split(' & ')[0]), names.index(h['preds'].split(' & ')[1]))
                   for h in hits if h['level'] == 2 and h['train_win'] >= 0.80]
        seen = set()
        for (i, j) in strong2:
            for k in keep:
                trip = tuple(sorted((i, j, k)))
                if k in (i, j) or trip in seen:
                    continue
                seen.add(trip)
                m = preds[i] & preds[j] & preds[k]
                if (m & tr).sum() < TRAIN_N_MIN:
                    continue
                r = evaluate(m, net, win, tr, te)
                if r and r['train_win'] >= TRAIN_WIN_MIN and r['train_exp'] > TRAIN_EXP_MIN:
                    r.update({'cfg': cfg, 'preds': f"{names[i]} & {names[j]} & {names[k]}",
                              'level': 3, 'base_te': base_te})
                    hits.append(r)

    # qualifying = clears held-out bar
    q = [h for h in hits if h['test_n'] >= TEST_N_MIN and h['test_win'] >= TEST_WIN_MIN]
    q.sort(key=lambda h: (h['test_win'], h['train_win'], h['train_n']), reverse=True)
    print(f"  combos passing train guardrails: {len(hits)} | clearing held-out >=80% (n>={TEST_N_MIN}): {len(q)}", flush=True)
    for h in q[:8]:
        print(f"    [{h['preds']}]  train {h['train_win']:.1%}/n{h['train_n']} exp{h['train_exp']*100:+.2f}% "
              f"| HELD-OUT {h['test_win']:.1%}/n{h['test_n']} exp{h['test_exp']*100:+.2f}%  (base {h['base_te']:.0%})", flush=True)
    all_hits.extend(hits)

# save everything
df_hits = pd.DataFrame(all_hits)
out_csv = f"{ART}/confluence_hits_L{MAX_LEVEL}.csv"
if len(df_hits):
    df_hits.to_csv(out_csv, index=False)

winners = [h for h in all_hits if h['test_n'] >= TEST_N_MIN and h['test_win'] >= TEST_WIN_MIN and h['train_exp'] > 0]
winners.sort(key=lambda h: (h['test_win'], h['train_n']), reverse=True)
print("\n" + "=" * 90)
print(f"TOTAL combos passing train guardrails: {len(all_hits)}")
print(f"WINNERS (held-out >=80%, n>={TEST_N_MIN}, positive train exp): {len(winners)}")
for h in winners[:25]:
    print(f"  {h['cfg']} | [{h['preds']}] | train {h['train_win']:.1%}/n{h['train_n']} "
          f"| HELD-OUT {h['test_win']:.1%}/n{h['test_n']} exp{h['test_exp']*100:+.2f}%")
print(f"\nsaved -> {out_csv}")
