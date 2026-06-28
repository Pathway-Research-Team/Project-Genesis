# [edge-prosecutor 2026-06-23] Candidate #1 falsification scaffolding:
#  (a) basket-overlap: how much of QQQ/IWM variance is just SPY (is "dispersion" real?)
#  (b) is the index-vs-component IV spread mostly common short-index-vega (VRP in costume)?
# Uses cached daily bars (returns proxy for realized; IV decomposition needs chains we mostly lack pre-2026 for QQQ/IWM).
import glob, numpy as np, pandas as pd

def load_daily(t):
    f=f'.cache/daily_{t}_2018_2026.parquet'
    df=pd.read_parquet(f)
    # normalize columns
    cols={c.lower():c for c in df.columns}
    cc = cols.get('close') or cols.get('c')
    s = df[cc].astype(float)
    s.index = pd.to_datetime(df[cols.get('date') or cols.get('t') or df.columns[0]]) if ('date' in cols or 't' in cols) else df.index
    return np.log(s).diff().dropna()

try:
    rs = {t: load_daily(t) for t in ['SPY','QQQ','IWM']}
    R = pd.DataFrame(rs).dropna()
    print(f"Daily return overlap window: {R.index.min()} .. {R.index.max()} ({len(R)} days)")
    C = R.corr()
    print("\nReturn correlation matrix (the 'dispersion' premise: low corr = real dispersion to trade):")
    print(C.round(3).to_string())
    print("\nR^2 of QQQ and IWM explained by SPY (single-factor regression):")
    for t in ['QQQ','IWM']:
        b = np.polyfit(R['SPY'], R[t], 1)
        pred = np.polyval(b, R['SPY'])
        ss_res = ((R[t]-pred)**2).sum(); ss_tot=((R[t]-R[t].mean())**2).sum()
        print(f"  {t}: R^2 vs SPY = {1-ss_res/ss_tot:.3f}  (beta={b[0]:.2f})")
    print("\nINTERPRETATION: implied-correlation dispersion needs COMPONENTS that move independently.")
    print("QQQ/IWM are themselves baskets ~85%+ inside the same large-cap complex as SPY.")
except Exception as e:
    print("daily load failed:", e)
    import traceback; traceback.print_exc()
