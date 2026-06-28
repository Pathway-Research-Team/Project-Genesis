# [options-economist 2026-06-24] Throwaway: tail survivability of the gated 0DTE put-seller.
# Reason: the cache starts 2022-01 -> MISSES Mar-2020 COVID & Feb-2018 vol cluster. A put-seller's whole
#         risk is the unsampled crash cluster. Defined-risk caps per-day loss at width but a CLUSTER of
#         max-loss days can erase many months of credit. Measure max-DD in CREDITS-of-runway and inject
#         a synthetic Mar-2020-style cluster (5 consecutive near-max-loss days) at worst point.
import os, glob
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
df=pd.read_parquet(f"{CACHE}/pw1_audit_QQQ.parquet").sort_values('day').reset_index(drop=True)
WIDTH=5.0; FEE=0.02
for gate in [0.50,0.65]:
    g=df[df.prob>=gate].sort_values('day').reset_index(drop=True)
    net=g['net'].values; eq=np.cumsum(net)
    dd=float((np.maximum.accumulate(eq)-eq).max())
    avg_credit=g['credit'].mean(); avg_net_win=net[net>0].mean()
    # realized worst clustered loss
    worst5=float(pd.Series(net).rolling(5).sum().min())
    # max-loss per day (worst case) = -(WIDTH-credit+FEE)
    maxloss_day = -(WIDTH - avg_credit + FEE)
    # inject a 5-day cluster of max-loss at the running peak; how many days of avg-win to recover?
    cluster_loss = 5*maxloss_day
    recover_days = -cluster_loss/avg_net_win
    print(f"gate>={gate:.2f}: n={len(g)} total={eq[-1]:+.1f}/sh  realized maxDD={dd:.2f}/sh  worst-realized-5d={worst5:+.2f}/sh")
    print(f"          avg credit={avg_credit:.3f} avg net-win={avg_net_win:+.3f} | per-day max loss≈{maxloss_day:.2f}/sh")
    print(f"          INJECTED Mar-2020-style 5-day max-loss cluster = {cluster_loss:.1f}/sh  -> needs ~{recover_days:.0f} winning days to recover")
    # equity after injecting cluster at the worst existing trough
    trough_i=int(np.argmin(np.maximum.accumulate(eq)-eq))  # not exact; use min eq idx
    print(f"          (1-lot $5 spread on 100sh = ${cluster_loss*100:.0f} cluster loss vs ${avg_net_win*100:.0f}/winning-day)")
