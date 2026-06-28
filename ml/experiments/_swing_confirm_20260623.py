# [edge-prosecutor 2026-06-23] Confirm: strongest capitulation cell is a regime/survivorship artifact.
import os,sys,numpy as np,pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import daily_dip_lib as L
from PROSECUTE_swing_reversion_20260623 import signal_frame,trig_capitulation,dedup_episodes,nets_at,random_window_null,block_bootstrap_ci,COST

def show(tk,lb,thr,hold):
    sf=signal_frame(L.load_daily(tk))
    mask=trig_capitulation(sf,lb,thr)
    pos=np.where(mask.values)[0]; pos=pos[(pos+1+hold)<len(sf)]
    epi=dedup_episodes(pos,min_gap=hold)
    nt=nets_at(sf,epi,hold,COST); nets=nt['ret']; dates=pd.to_datetime(nt['entry_date'])
    n=len(nets); mean=np.mean(nets)
    print(f"\n=== {tk} drop<={int(thr*100)}%/{lb}d hold={hold}  episodes={n} mean={mean*100:+.2f}% win={np.mean(nets>0)*100:.0f}% ===")
    # per-episode dates+returns
    yrs=dates.year
    for y in sorted(set(yrs)):
        m=yrs==y; print(f"   {y}: n={m.sum():>2} mean={nets[m].mean()*100:+.2f}%  rets={[f'{x*100:+.1f}' for x in nets[m]]}")
    # DROP-BEST-YEAR robustness
    by_year={y:nets[yrs==y].mean() for y in set(yrs)}
    best=max(by_year,key=by_year.get)
    keep=nets[yrs!=best]
    print(f"   drop-best-year({best}, +{by_year[best]*100:.2f}%): remaining n={len(keep)} mean={keep.mean()*100:+.2f}%")
    ci=block_bootstrap_ci(keep); print(f"   drop-best-year block-bootstrap CI=[{ci[0]*100:+.2f},{ci[1]*100:+.2f}]%  CI-lo>0? {ci[0]>0}")
    # bear-year only (2008,2020,2022) vs bull
    bear=nets[np.isin(yrs,[2008,2020,2022])]; bull=nets[~np.isin(yrs,[2008,2020,2022])]
    print(f"   CRASH-YEARS(08/20/22) n={len(bear)} mean={bear.mean()*100 if len(bear) else float('nan'):+.2f}% | OTHER n={len(bull)} mean={bull.mean()*100:+.2f}%")

for cell in [('QQQ',7 if False else 5,-0.07,5),('QQQ',5,-0.05,5),('SPY',5,-0.05,5)]:
    show(*cell)
# Note: lb passed as positional; fix QQQ -7/5 (lb=5)
print("\n--- explicit QQQ -7%/5d h5 (the 83%-win headline) ---")
show('QQQ',5,-0.07,5)

# [edge-prosecutor 2026-06-23] KILL: no swing long-reversion trigger survives the underlying gate.
# Reason: 0/72 cells pass {block-CI-lo>0 AND random-window p_drift<0.05 AND Sharpe>B&H}; bounce REVERSES in real crashes.
# Revisit: only with genuinely new data class (options/IV, breadth, flow) — not more daily price-action backtesting.
