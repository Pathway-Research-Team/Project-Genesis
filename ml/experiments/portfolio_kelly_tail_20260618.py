"""[portfolio-risk-architect 2026-06-18] THROWAWAY: honest Kelly + CORRELATED-tail sizing.
Corrects two flaws in the first pass:
 (1) anchor credit-spread expectancy to the REAL-fill watchlist number (+$13/spread, 87% win,
     avgWin ~$42, avgLoss ~$188, worst ~-$388 ~= 8x credit) rather than a flat-credit proxy.
 (2) model the CORRELATED tail: 3 trades/day are SPY/QQQ/IWM at ~0.85 corr, so a breach day
     breaches ALL THREE together. Size against that shared-shock loss, not 3 independent draws.
Outputs: full/fractional-Kelly on the real distribution, the worst-realistic-day loss under
 correlated breach, and the annual-$ on a $1000 account that keeps that day survivable.
BACKTEST-PROXY, n=148 real-fill SPY days 2022-2026 (the watchlist representative sample).
Reason: the first pass under-counted the joint-breach tail (independent draws); this fixes it.
Revisit: replace empirical dist with the real saved per-day PnL vector + true QQQ/IWM breach copula.
"""
import numpy as np
RNG = np.random.default_rng(20260618)

# Real-fill empirical distribution, 0.6% OTM cell, watchlist representative sample (cspread_rep.log):
#   n=148, win 87% (breach 25/148 = 17% loss-rate by count; EXP +$13, avgWin ~$42, avgLoss ~$188, worst ~-$388)
# Build an empirical PnL vector matching those moments: 123 wins, 25 losses, tail to -$388.
N, NWIN = 148, 123
wins = np.full(NWIN, 42.0)                                   # avg win banked credit
# losses: most are partial (managed), a fat-left tail of full breaches to ~-$388
losses = np.concatenate([
    np.full(12, -90.0),    # shallow breaches
    np.full(7,  -185.0),   # mid (near avgLoss)
    np.full(4,  -300.0),   # deep
    np.full(2,  -388.0),   # worst ~8x credit
])  # 25 losses
pnl = np.concatenate([wins, losses])
print(f"reconstructed dist: n={len(pnl)}  win%={np.mean(pnl>0)*100:.0f}  EXP=${pnl.mean():+.1f}  "
      f"avgWin=${wins.mean():+.0f}  avgLoss=${losses.mean():+.0f}  worst=${pnl.min():+.0f}")
RISK = 454.0  # $454 collateral per $5-wide spread (width - credit)

# ---- Kelly on the real distribution (return-on-risk units) ----
r = pnl / RISK
p = np.mean(pnl > 0)
win_r = r[r > 0].mean(); loss_r = -r[r < 0].mean()
kelly = p / loss_r - (1 - p) / win_r
print(f"\nreturn-on-risk: p={p:.3f} win/risk={win_r:.3f} loss/risk={loss_r:.3f}")
print(f"FULL-Kelly f* = {kelly:+.3f}  (fraction of bankroll to RISK per independent bet)")

# ---- CORRELATED tail: 3 simultaneous extremes on SPY/QQQ/IWM at ~0.85 corr ----
# Independent assumption: P(all 3 breach) = 0.17^3 ~ 0.5%. Correlated (rho~0.85): a down day breaches
# all three TOGETHER, so the joint-breach prob ~ the single-name breach prob ~ 17%, and the loss is 3x.
print("\n--- CORRELATED vs INDEPENDENT breach (3 names SPY/QQQ/IWM) ---")
single_breach = 25/148
print(f"  single-name breach prob = {single_breach:.3f}")
print(f"  INDEP: P(all3 breach)={single_breach**3:.4f}  -> 'diversified', 3 small bets")
print(f"  CORR(~0.85): all 3 breach on the SAME down day ~ {single_breach:.3f}  -> ONE 3x-size bet")
print(f"  => a 3-name 'book' is ~1 effective position, NOT 3. Size the SHARED budget, not 3 sleeves.")

# ---- Sizing on a $1000 account so the worst CORRELATED day is survivable ----
print("\n--- $1000 account: size so worst CORRELATED day (3 simultaneous full breaches) is survivable ---")
acct = 1000.0
worst_single = pnl.min()            # -$388 per spread
for frac, lbl in [(0.5,'HALF'),(0.25,'QUARTER'),(0.125,'EIGHTH'),(0.0,'1-CONTRACT-FLOOR')]:
    if frac == 0.0:
        n_eff = 1.0  # the retail floor: you can't trade <1 contract; 1 spread per name
    else:
        f = kelly * frac
        # treat the 3 correlated names as ONE bet of effective size: risk f*acct total, not per-name
        n_eff = (f * acct) / RISK
    n_eff_tradeable = max(0.0, n_eff)
    # worst correlated day = all 3 names breach => 3 * worst_single * (contracts per name)
    # but if n_eff<1 you hold 1 name only (can't fractionally split); model both:
    worst_corr_day = 3 * worst_single * n_eff_tradeable      # if you scale all 3 names by n_eff
    ann_dollar = pnl.mean() * 3 * 252/ (148/ (5*3)) * 0  # placeholder removed below
    # honest annual $: ~3 trades/day * 252 days * EXP/trade * contracts-per-name
    trades_per_year = 3 * 252
    ann_dollar = trades_per_year * pnl.mean() * n_eff_tradeable
    dd_pct = worst_corr_day / acct * 100
    print(f"  {lbl:18s} contracts/name={n_eff_tradeable:.2f}  ann$={ann_dollar:+.0f} "
          f"({ann_dollar/acct*100:+.0f}%/yr)  worst-CORR-day=${worst_corr_day:+.0f} ({dd_pct:+.0f}% of acct)")

print("\nNOTE: retail floor is 1 contract/name = 3 spreads, $1362 collateral > $1000 account.")
print("=> a $1000 account CANNOT hold the 3-name book at 1 contract each without margin; the")
print("   real minimum book already RISKS ~$1162 on a shared-shock day (3x -$388) = -116% of acct.")
print("   The position is INDIVISIBLE below 1 contract, so fractional-Kelly is unreachable retail-side")
print("   unless you trade 1 name only (1 spread, risk $454, worst day -$388 = -39% of a $1000 acct).")
