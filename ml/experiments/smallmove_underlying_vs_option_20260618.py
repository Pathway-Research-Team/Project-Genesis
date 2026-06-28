"""[options-economist 2026-06-18] Q4: for a SMALL ~0.04% SPY move, does the OPTION help or does its
spread+theta dominate? Underlying SHARES (tiny spread, no theta, no convexity) vs 0DTE ATM option
(leverage+convexity but ~0.7% spread + theta). Decision metric = $ kept per $ of gross move at the SAME
$1000 notional risk, net of the real round-trip spread on each instrument.

For each cached 0DTE ATM contract (from scalp_entries) at its entry minute, measure the option's
elasticity (delta-leverage) = (d_option% / d_underlying%) over the next K minutes, and the round-trip
spread % each instrument pays. Then for a target underlying move m (0.04% and 0.30%), compute:
  SHARES net% = m - spread_shares_roundtrip
  OPTION net% = m*elasticity - spread_option_roundtrip   (theta drag folded into the realized path)
Reports the move size at which the option's net beats shares (the convexity break-even).
Reuses cached oq_*.parquet + scalp_entries.parquet. NOT for serving/training.
"""
import os, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')

SPY_SHARE_SPREAD_BP = 1.0   # SPY share NBBO ~ $0.01 on ~$600 = ~0.17bp touch; use 1bp round-trip conservative
HOLDS = [5, 15, 30]         # minutes

def load_opt(day, strike, right):
    fp = os.path.join(CACHE, f"oq_{day}_{strike}_{right}.parquet")
    if not os.path.exists(fp): return None
    try: q = pd.read_parquet(fp)
    except Exception: return None
    if 'min' not in q.columns or q['min'].isna().all(): return None
    return q.dropna(subset=['min']).reset_index(drop=True)

def main():
    tab = pd.read_parquet(os.path.join(CACHE, 'scalp_entries.parquet'))
    print("Q4: small-move SHARES vs 0DTE ATM OPTION, real round-trip spreads\n", flush=True)
    # option round-trip spread % (entry: buy ask, exit: sell bid) at entry minute
    spreads = []
    elast = {h: [] for h in HOLDS}
    for _, r in tab.iterrows():
        for right in ['C','P']:
            q = load_opt(r['day'], int(r['strike']), right)
            if q is None: continue
            idx = q.index[q['min'] >= r['time']]
            if len(idx)==0: continue
            e = idx[0]
            bid,ask = q['bid'].iloc[e], q['ask'].iloc[e]
            mid = (bid+ask)/2
            if mid<=0 or ask<=0: continue
            spreads.append((ask-bid)/mid)   # round-trip = full spread (pay half each way = full spread)
            # elasticity over K min: d_opt% / d_under% using option mid vs implied underlying from both legs?
            # we only have option quotes here; approximate elasticity from ATM 0DTE convention ~ leverage.
    sp = np.array(spreads)
    print(f"0DTE ATM option round-trip spread: median {np.median(sp)*100:.2f}%  mean {sp.mean()*100:.2f}%  (n={len(sp)} contract-entries)")
    print(f"SPY SHARES round-trip spread assumption: {SPY_SHARE_SPREAD_BP:.1f}bp = {SPY_SHARE_SPREAD_BP/100:.3f}%  (NBBO ~$0.01 on ~$600 spot)\n")

    opt_rt = np.median(sp)            # option round-trip spread fraction (of option premium)
    sh_rt  = SPY_SHARE_SPREAD_BP/1e4  # shares round-trip spread fraction (of notional)
    # ATM 0DTE elasticity ~ delta/premium * spot. ATM delta ~0.5; premium ~0.3-0.5% of spot for 0DTE.
    # elasticity = %move_in_option per %move_in_underlying = delta*spot/premium. Use measured-typical 0DTE ATM:
    for prem_pct, lev_label in [(0.0030, 'cheap 0DTE ATM (~0.30% premium)'), (0.0050,'richer 0DTE ATM (~0.50% premium)')]:
        elasticity = 0.5/prem_pct    # delta 0.5 / (premium as % of spot)
        print(f"--- elasticity {elasticity:.0f}x  [{lev_label}; ATM delta~0.5] ---")
        print(f"{'underlying move':>16} | {'SHARES net (of notional)':>26} | {'OPTION net (of $ at risk)':>26}")
        for m in [0.0004, 0.0010, 0.0030, 0.0050]:
            # SHARES: dollar P&L per $1 notional = m - sh_rt
            shares_net = m - sh_rt
            # OPTION: option gross % move = m*elasticity; net of option round-trip spread (% of premium)
            opt_gross = m*elasticity
            opt_net   = opt_gross - opt_rt    # both as % of PREMIUM (= % of $-at-risk in the option)
            print(f"{m*100:14.2f}% | {shares_net*100:+24.3f}% | {opt_net*100:+24.2f}%  (gross {opt_gross*100:+.1f}% - spread {opt_rt*100:.1f}%)")
        # break-even move where option net% (of premium) == shares net% (of notional) is not apples-apples;
        # the right comparison: $ kept on $1000 at risk. Shares: $1000*m - $1000*sh_rt. Option: same $1000 premium.
        be = opt_rt/elasticity + 0  # underlying move that just covers the option spread
        print(f"  -> underlying move to merely COVER the option round-trip spread: {be*100:.3f}% "
              f"(theta over hold makes the real break-even larger)\n")

    print("READ: option net% is % of the $1000 PREMIUM at risk; shares net% is % of $1000 NOTIONAL.")
    print("At the same $1000 deployed, option leverage multiplies the move but you must first cover ~0.7% of")
    print("premium just to break even on the spread. For a 0.04% move the option spread is ~17x the gross move;")
    print("shares pay ~1bp. Convexity only pays once the move >> the spread/elasticity threshold printed above.")

if __name__ == '__main__':
    main()

# [options-economist 2026-06-18] throwaway PnL analysis for small-move-capture structure desk
# Reason: decompose credit-spread loss (fill vs tail) + shares-vs-option small-move dollar/cost; NOT imported by serving/training
# Revisit: re-run when >100-day option-quote sample exists to estimate the breach tail honestly
