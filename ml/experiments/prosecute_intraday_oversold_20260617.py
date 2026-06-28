# [edge-prosecutor 2026-06-16] Refuting controls for intraday oversold-bounce LONG, 6/17 decision.
# Reason: KILL-test the rsi<30 & adx>25 SPY long vs base-rate drift, B&H, cost, regime, 2026 decay.
# Revisit: throwaway; re-run if cache refreshed.
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import engine as E, indicators as IND, intraday_engine as IE

data = IE.load_all_hourly()
COST_BT = 2e-4   # what the backtest used (2bp)
COST_LIVE = 5e-4 # brief: 5bp + spread realism

def windows_buyhold(h, mask, H):
    """Buy-and-hold SPY over the SAME t+1..t+H window the signal trades. Net of nothing (drift control)."""
    o = h['Open'].values; c = h['Close'].values; n=len(h)
    rets=[]
    idx=np.where(mask)[0]
    for t in idx:
        if t+1>=n: continue
        last=min(t+H, n-1)
        if t+1>last: continue
        rets.append((c[last]-o[t+1])/o[t+1])
    return np.array(rets)

def stats(net):
    if len(net)==0: return (0,np.nan,np.nan,np.nan)
    win=(net>0).mean(); exp=net.mean()
    g=net[net>0].sum(); b=-net[net<0].sum()
    pf=g/b if b>0 else np.inf
    return (len(net), win, exp, pf)

print("="*90)
print("REFUTING CONTROLS — intraday oversold LONG  rsi<30 & adx>25  tp0.5/sl2.0/H12  (eval thru 2026-06-10 cache)")
print("="*90)

for tk in ['SPY']:
    h, ind = data[tk]
    H=12
    net,win = E.label_forward(h,'long',0.5,2.0,H)
    valid=~np.isnan(net)
    yr = pd.to_datetime(h.index).year.values
    sig = (ind['rsi14'].values<30) & (ind['adx'].values>25)
    sigv = sig & valid

    # 1) HEADLINE replicate (2bp cost as built)
    print(f"\n[{tk}] bars total={int(valid.sum())}  signal-armed bars(all yrs)={int(sigv.sum())}")
    print(f"  HEADLINE bracket-net (2bp): {stats(net[sigv])}")

    # 2) ALL-BARS BASE RATE (drift floor — same bracket, no signal)
    print(f"  CONTROL A base-rate ALL bars same bracket: {stats(net[valid])}   <-- drift floor")

    # 3) PLAIN HIGHER-RSI-CUTOFF (no adx, no plumbing) — does the adx gate add anything?
    for rc in (35,30,25):
        m=(ind['rsi14'].values<rc)&valid
        print(f"  CONTROL B rsi<{rc} alone (no adx): {stats(net[m])}")

    # 4) SPY BUY-AND-HOLD over identical 12h windows (is the 'edge' just holding SPY?)
    bh=windows_buyhold(h, sigv, H)
    print(f"  CONTROL C buy&hold over same {H}h windows: n={len(bh)} win={(bh>0).mean():.1%} mean={bh.mean()*100:+.3f}%  (raw, no bracket)")
    bh_all=windows_buyhold(h, valid, H)
    print(f"  CONTROL C' buy&hold over ALL {H}h windows:  n={len(bh_all)} win={(bh_all>0).mean():.1%} mean={bh_all.mean()*100:+.3f}%")

    # 5) 2026 decay + cost-stress on the headline
    for y in (2024,2025,2026):
        m=sigv&(yr==y)
        print(f"  YEAR {y}: {stats(net[m])}")
    # cost stress: re-net at 5bp (add 3bp more cost vs the 2bp baked in)
    net5 = net - (COST_LIVE-COST_BT)
    print(f"  COST-STRESS headline @5bp (vs 2bp): {stats(net5[sigv])}")
    m26=sigv&(yr==2026)
    print(f"  COST-STRESS 2026-only @5bp: {stats(net5[m26])}")

    # 6) live state at last bar
    print(f"\n  LAST hourly bar {h.index[-1]}: close={h['Close'].values[-1]:.2f} rsi={ind['rsi14'].values[-1]:.1f} adx={ind['adx'].values[-1]:.1f} atr14h={ind['atr14'].values[-1]:.2f} ({ind['atr_pct'].values[-1]*100:.2f}%) z20={ind['z20'].values[-1]:+.2f}")
    print(f"  SIGNAL ARMED at last bar? {bool(sig[-1])}   (needs rsi<30 & adx>25)")
