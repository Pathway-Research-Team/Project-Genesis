"""[research-lab 2026-06-19] Extract V6 LATE-session (model B) high-confidence predictions on the OOS holdout,
using the DE-LEAKED staging models. Model B: target = close > price_11am, DECIDED at the 14:00 ET bar.
Tradeable entry = 14:00 (when the signal exists). Output: .cache/v6_preds_late_deleaked.parquet
[ticker, day, prob, pred_dir, label(close>11am), highconf]
"""
import os, sys, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import promote_models as PM
EH, EL = 0.75, 0.25
rows = []
for ticker in ['SPY', 'QQQ', 'IWM']:
    pkl = os.path.join(os.path.dirname(__file__), 'models', f'{ticker.lower()}_intraday_v6.pkl')  # de-leaked staging
    with open(pkl, 'rb') as f:
        cand = pickle.load(f)
    dec = PM.evaluate_intraday(cand, ticker)
    late = dec.get('late', [])
    for (day, prob, label) in late:
        rows.append(dict(ticker=ticker, day=str(day), prob=float(prob),
                         pred_dir=1 if prob >= 0.5 else -1, label=int(label),
                         highconf=bool(prob >= EH or prob <= EL)))
    nhc = sum(1 for r in rows if r['ticker'] == ticker and r['highconf'])
    print(f"{ticker}: {len(late)} late decisions, {nhc} high-confidence")
df = pd.DataFrame(rows)
out = os.path.join(os.path.dirname(__file__), 'experiments', '.cache', 'v6_preds_late_deleaked.parquet')
df.to_parquet(out)
hc = df[df.highconf]
print(f"\nLATE high-conf days: {len(hc)}; LABEL accuracy (close>11am): "
      f"{((hc['pred_dir']>0)==(hc['label']>0)).mean()*100:.1f}%  -> {out}")
