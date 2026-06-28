"""Walk-forward / per-year validator for confluence candidates.

Distinguishes a REAL persistent edge from a single-regime (2026) fluke. For a given (config, predicate combo)
it reports win rate / N / expectancy / base-rate per YEAR pooled across SPY+QQQ+IWM, plus stability stats
(min-year win, fraction of years >=80%, full-train win, held-out 2026 win). Also reports LIFT over base.

Run modes:
  python validate.py                 -> loads top candidates from confluence_hits_L3.csv (rank by lift), validates them
  python validate.py "long" 0.5 2.0 10 "expansion,adx>25"   -> validate one explicit setup
"""
import os, sys, ast
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import engine as E

ART = os.path.join(os.path.dirname(__file__), '..', 'artifacts')
_DATA = None


def data():
    global _DATA
    if _DATA is None:
        _DATA = E.load_all()
    return _DATA


def setup_arrays(direction, tp, sl, H):
    """Pooled arrays + per-row year + predicate dict (name->bool) across tickers."""
    nets, wins, years, tickers, preds_by_name = [], [], [], [], None
    names = None
    pred_cols = {}
    for tk in E.TICKERS:
        df, ind = data()[tk]
        net, win = E.label_forward(df, direction, tp, sl, H)
        P = E.build_predicates(ind, df)
        if names is None:
            names = list(P.keys())
            pred_cols = {n: [] for n in names}
        valid = ~np.isnan(net)
        nets.append(net); wins.append(win.astype(float))
        yr = pd.to_datetime(df.index).year.values.astype(float)
        yr[~valid] = np.nan
        years.append(yr); tickers.append(np.array([tk] * len(df)))
        for n in names:
            pred_cols[n].append(np.asarray(P[n]).astype(bool))
    net = np.concatenate(nets); win = np.concatenate(wins)
    year = np.concatenate(years); tkr = np.concatenate(tickers)
    preds = {n: np.concatenate(pred_cols[n]) for n in names}
    valid = ~np.isnan(net)
    return net, win, year, tkr, preds, valid


def combo_mask(preds, names):
    m = None
    for n in names:
        m = preds[n] if m is None else (m & preds[n])
    return m


def validate(direction, tp, sl, H, combo_names, verbose=True):
    net, win, year, tkr, preds, valid = setup_arrays(direction, tp, sl, H)
    m = combo_mask(preds, combo_names) & valid
    base = win[valid]
    rows = []
    for y in range(2011, 2027):
        yv = (year == y) & valid
        sub = m & yv
        n = int(sub.sum())
        bw = float(win[yv].mean()) if yv.sum() else float('nan')
        rows.append((y, n, float(win[sub].mean()) if n else float('nan'),
                     float(net[sub].mean()) if n else float('nan'), bw))
    R = pd.DataFrame(rows, columns=['year', 'n', 'win', 'exp', 'base'])
    yrs_with_trades = R[R['n'] >= 5]
    train = m & valid & (year <= 2025)
    test = m & valid & (year == 2026)
    summary = {
        'combo': ' & '.join(combo_names), 'cfg': f"{direction} tp={tp} sl={sl} H={H}",
        'train_n': int(train.sum()), 'train_win': float(win[train].mean()) if train.sum() else float('nan'),
        'train_exp': float(net[train].mean()) if train.sum() else float('nan'),
        'test_n': int(test.sum()), 'test_win': float(win[test].mean()) if test.sum() else float('nan'),
        'base_train': float(win[valid & (year <= 2025)].mean()),
        'base_test': float(win[valid & (year == 2026)].mean()),
        'min_year_win': float(yrs_with_trades['win'].min()) if len(yrs_with_trades) else float('nan'),
        'frac_years_80': float((yrs_with_trades['win'] >= 0.80).mean()) if len(yrs_with_trades) else float('nan'),
        'n_years': int(len(yrs_with_trades)),
    }
    summary['lift_train'] = summary['train_win'] - summary['base_train']
    if verbose:
        print(f"\n### {summary['cfg']} | [{summary['combo']}]")
        print(f"  TRAIN win {summary['train_win']:.1%} (base {summary['base_train']:.1%}, "
              f"lift {summary['lift_train']*100:+.1f}pts) n={summary['train_n']} exp{summary['train_exp']*100:+.2f}%")
        print(f"  HELD-OUT 2026 win {summary['test_win']:.1%} (base {summary['base_test']:.1%}) n={summary['test_n']}")
        print(f"  per-year stability: min-year win {summary['min_year_win']:.1%}, "
              f"{summary['frac_years_80']:.0%} of {summary['n_years']} yrs >=80%")
        with pd.option_context('display.width', 200):
            print(R.to_string(index=False,
                  formatters={'win': '{:.1%}'.format, 'exp': '{:+.2%}'.format, 'base': '{:.1%}'.format}))
    return summary, R


def main():
    if len(sys.argv) >= 6:
        direction, tp, sl, H = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
        combo = [s.strip() for s in sys.argv[5].split(',')]
        validate(direction, tp, sl, H, combo)
        return
    # else: load L3 hits, rank by held-out lift, validate the top ones
    csv = f"{ART}/confluence_hits_L3.csv"
    if not os.path.exists(csv):
        print(f"no {csv} yet"); return
    h = pd.read_csv(csv)
    h = h[(h['test_n'] >= 25) & (h['test_win'] >= 0.80) & (h['train_exp'] > 0)].copy()
    h['lift_te'] = h['test_win'] - h['base_te']
    # prefer real edge: high held-out lift AND multi-condition AND decent test_n
    h = h.sort_values(['lift_te', 'train_win', 'test_n'], ascending=False)
    print(f"validating top candidates by held-out lift (of {len(h)} held-out winners) ...")
    seen = set()
    count = 0
    summaries = []
    for _, row in h.iterrows():
        combo = [s.strip() for s in str(row['preds']).split('&')]
        key = (row['cfg'], tuple(sorted(combo)))
        if key in seen:
            continue
        seen.add(key)
        d = row['cfg'].split()
        direction = d[0]; tp = float(d[1].split('=')[1]); sl = float(d[2].split('=')[1]); H = int(d[3].split('=')[1])
        s, _ = validate(direction, tp, sl, H, combo)
        summaries.append(s)
        count += 1
        if count >= 20:
            break
    S = pd.DataFrame(summaries)
    if len(S):
        S.to_csv(f"{ART}/confluence_validated.csv", index=False)
        # robust winners: held-out >=80% AND min-year-win >=70% AND positive train exp AND real lift
        robust = S[(S['test_win'] >= 0.80) & (S['min_year_win'] >= 0.70) &
                   (S['train_exp'] > 0) & (S['lift_train'] >= 0.05) & (S['test_n'] >= 25)]
        print("\n" + "=" * 90)
        print(f"ROBUST candidates (held-out>=80%, min-year>=70%, lift>=5pts, +exp): {len(robust)}")
        for _, r in robust.sort_values('lift_train', ascending=False).iterrows():
            print(f"  {r['cfg']} | [{r['combo']}] | train {r['train_win']:.0%} lift+{r['lift_train']*100:.0f} "
                  f"| 2026 {r['test_win']:.0%}/n{int(r['test_n'])} | min-yr {r['min_year_win']:.0%}")


if __name__ == '__main__':
    main()
