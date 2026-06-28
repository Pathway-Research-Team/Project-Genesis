"""[options-economist 2026-06-18] Decomposition: how much of the 0DTE SPY put-credit-spread
loss is the BID-ASK CROSSING (taker fills) vs the BREACH TAIL — and do MID/PASSIVE fills flip it?

Re-prices the EXACT same spreads as option_cspread_20260618.py (cspread.log) under 3 fill models:
  TAKER  : sell short@BID, buy long@ASK              (cross both legs = pay full 2-leg spread)
  MID    : both legs at mid                          (earn nothing, pay nothing on the spread)
  MAKER  : sell short@ASK, buy long@BID              (earn the half-spread on both legs; optimistic upper bound)
Same hold-to-expiry intrinsic settlement. Reports per OTM offset:
  EXP(taker), EXP(mid), EXP(maker), and the spread-cost wedge = EXP(maker)-EXP(taker) = the full
  round-trip 2-leg bid-ask in dollars. Decomposes EXP into credit-collected vs breach-tail-paid.
NOT for serving/training. Reuses cached oqP_*.parquet quotes + cspread_days.parquet.
Run: ml/venv_theta/bin/python ml/experiments/cspread_filldecomp_20260618.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
WIDTH = 5
OFFSETS = [0.004, 0.006, 0.008]

def pq_open(day_str, strike):
    fp = os.path.join(CACHE, f"oqP_{day_str}_{strike}.parquet")
    if not os.path.exists(fp): return None
    try: q = pd.read_parquet(fp)
    except Exception: return None
    if 'min' not in q.columns: return None
    s = q.dropna(subset=['min']); s = s[s['min'] >= '09:35']
    if len(s) == 0: return None
    return float(s['bid'].iloc[0]), float(s['ask'].iloc[0])

def main():
    tab = pd.read_parquet(os.path.join(CACHE, 'cspread_days.parquet'))
    print(f"PUT CREDIT SPREAD fill decomposition, {len(tab)} days, ${WIDTH}-wide, hold-to-expiry, fills @09:35\n", flush=True)
    print(f"{'offset':>7} {'n':>3} {'win%':>5} {'breach':>6} | "
          f"{'EXP_taker':>9} {'EXP_mid':>8} {'EXP_maker':>9} | "
          f"{'spreadWedge':>11} {'breachTail$':>11} {'credit_mid$':>11}")
    print('-'*95)
    for off in OFFSETS:
        rows = []
        for _, r in tab.iterrows():
            spot, close = r['spot'], r['close']
            Ks = int(round(spot*(1-off))); Kl = Ks - WIDTH
            qs = pq_open(r['day'], Ks); ql = pq_open(r['day'], Kl)
            if qs is None or ql is None: continue
            sb, sa = qs; lb, la = ql
            cr_taker = sb - la            # sell short@bid, buy long@ask
            cr_mid   = ((sb+sa)/2) - ((lb+la)/2)
            cr_maker = sa - lb            # sell short@ask, buy long@bid (best case)
            if cr_mid <= 0: continue
            owed = max(Ks-close,0) - max(Kl-close,0)
            rows.append(dict(cr_taker=cr_taker*100, cr_mid=cr_mid*100, cr_maker=cr_maker*100,
                             owed=owed*100, breach=(close < Ks)))
        if len(rows) < 8:
            print(f"{off*100:6.1f}% n={len(rows)} (thin)"); continue
        d = pd.DataFrame(rows)
        exp_t = (d.cr_taker - d.owed).mean()
        exp_m = (d.cr_mid   - d.owed).mean()
        exp_k = (d.cr_maker - d.owed).mean()
        win = ((d.cr_taker - d.owed) > 0).mean()*100
        breach_tail = d.owed.mean()            # avg $ owed at settlement (the tail cost, fill-independent)
        spread_wedge = exp_k - exp_t           # full round-trip 2-leg bid-ask earned vs paid
        print(f"{off*100:6.1f}% {len(d):3d} {win:4.0f}% {int(d.breach.sum()):6d} | "
              f"{exp_t:+9.0f} {exp_m:+8.0f} {exp_k:+9.0f} | "
              f"{spread_wedge:11.0f} {breach_tail:11.0f} {d.cr_mid.mean():11.0f}")
    print("\nREAD:")
    print(" spreadWedge = EXP(maker)-EXP(taker) = the entire 2-leg round-trip bid-ask in $/spread.")
    print(" breachTail$ = avg intrinsic owed at expiry (fill-INDEPENDENT; the irreducible tail cost).")
    print(" If EXP_mid>0 but EXP_taker<0: the trade is ALL execution — viable ONLY on passive/mid fills.")
    print(" If EXP_mid<0 too: the breach tail beats even a free spread — structurally dead, not a fill problem.")

if __name__ == '__main__':
    main()

# [options-economist 2026-06-18] throwaway PnL analysis for small-move-capture structure desk
# Reason: decompose credit-spread loss (fill vs tail) + shares-vs-option small-move dollar/cost; NOT imported by serving/training
# Revisit: re-run when >100-day option-quote sample exists to estimate the breach tail honestly
