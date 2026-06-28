"""[calibration-regime-scientist 2026-06-18] supplemental trend/VIXY context. Read-only."""
import os, httpx
import numpy as np, pandas as pd
API = os.environ.get('POLYGON_API_KEY') or os.environ.get('NEXT_PUBLIC_POLYGON_API_KEY')
def fd(tk,s,e):
    r=httpx.get(f"https://api.polygon.io/v2/aggs/ticker/{tk}/range/1/day/{s}/{e}",
        params={'adjusted':'true','sort':'asc','limit':50000,'apiKey':API},timeout=30); r.raise_for_status()
    d=pd.DataFrame(r.json()['results']); d['date']=pd.to_datetime(d['t'],unit='ms').dt.date
    return d.rename(columns={'c':'Close','h':'High','l':'Low','o':'Open'}).set_index('date').sort_index()
for tk in ['SPY','QQQ','IWM','VIXY']:
    d=fd(tk,'2025-12-01','2026-06-18'); c=d['Close']
    px=c.iloc[-2]  # prior close (PIT)
    s20=c.iloc[-21:-1].mean(); s50=c.iloc[-51:-1].mean(); s200=c.iloc[:-1].tail(200).mean()
    # 20-day high/low position (chop vs trend)
    win=c.iloc[-21:-1]; pos=(px-win.min())/(win.max()-win.min()+1e-9)
    print(f"{tk}: prevC={px:.2f}  >SMA20:{px>s20}(+{(px/s20-1)*100:+.1f}%)  >SMA50:{px>s50}({(px/s50-1)*100:+.1f}%)  >SMA200(~):{px>s200}({(px/s200-1)*100:+.1f}%)  20d-pos={pos:.2f}")
# VIXY trailing percentile context
v=fd('VIXY','2025-09-01','2026-06-18')['Close']
print(f"\nVIXY today~{v.iloc[-1]:.2f}  prior={v.iloc[-2]:.2f}  trailing-60d min/med/max={v.iloc[-61:-1].min():.1f}/{v.iloc[-61:-1].median():.1f}/{v.iloc[-61:-1].max():.1f}  pct-rank(prior in 60d)={(v.iloc[-61:-1]<v.iloc[-2]).mean():.0%}")
