"""[research-lab 2026-06-18] Extract V6 high-confidence EARLY-session predictions on the OOS holdout,
so we can attach REAL option prices and test the dollar edge. Early target A = (close > open), traded at the
open. Uses the exact serving path via promote_models.evaluate_intraday on the DEPLOYED pickles.
Output: .cache/v6_preds_early.parquet  [ticker, day, prob, pred_dir(+1 up/-1 dn), label(1 up), highconf]
"""
import os, sys, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # ml/ on path for server/, config
import pandas as pd
import promote_models as PM

EXTREME_HIGH, EXTREME_LOW = 0.75, 0.25
rows = []
for ticker in ['SPY', 'QQQ', 'IWM']:
    pkl = os.path.join(os.path.dirname(__file__), 'v6_models', f'{ticker.lower()}_intraday_v6.pkl')
    with open(pkl, 'rb') as f:
        cand = pickle.load(f)
    dec = PM.evaluate_intraday(cand, ticker)
    early = dec.get('early', [])
    for (day, prob, label) in early:
        hc = prob >= EXTREME_HIGH or prob <= EXTREME_LOW
        pred_dir = 1 if prob >= 0.5 else -1
        rows.append(dict(ticker=ticker, day=str(day), prob=float(prob), pred_dir=pred_dir,
                         label=int(label), highconf=bool(hc)))
    n_hc = sum(1 for r in rows if r['ticker'] == ticker and r['highconf'])
    print(f"{ticker}: {len(early)} early decisions, {n_hc} high-confidence")
df = pd.DataFrame(rows)
out = os.path.join(os.path.dirname(__file__), 'experiments', '.cache', 'v6_preds_early.parquet')
df.to_parquet(out)
hc = df[df.highconf]
print(f"\nTotal high-confidence early days: {len(hc)} across 3 tickers")
print(f"  high-conf direction accuracy (pred_dir matches label): "
      f"{((hc['pred_dir']>0)==(hc['label']>0)).mean()*100:.1f}%")
print(f"saved -> {out}")
