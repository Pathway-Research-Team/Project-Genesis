# ⛔ RETRACTED 2026-06-22 — the 0DTE condor "survivor" was largely a SETTLEMENT BUG

The strategy in `2026-06-20_0dte-spy-put-spread-premium.md` and the deeper-edge log was **retracted** after the
2026-06-22 research-team audit found a per-leg `np.clip(x,0,W)` settlement error that booked MAX-LOSS days
(price through both strikes, ~7% of days, the big-move tail) as PROFITS. It inflated every dollar number ~3.6x.

## Corrected numbers (bug fixed: owed = max(0,short-eod) - max(0,long-eod); day-block 95% CI)
- SPY condor full 2022-26: +0.068/sh, CI [-0.021, +0.155] -> **NOT significant**. Put-only +0.034 [-0.044,+0.115] (dead).
- QQQ condor full: +0.087/sh, CI [-0.011, +0.183] -> marginal/touches zero. 2025-26 only: +0.189 [+0.009,+0.352] (barely sig).
- 2022 "bear survival" was the bug: corrected QQQ -0.083 (loss), SPY +0.006 (flat).
- Portfolio CAGR @4%: **+15%** (was +123%) — and that's BEFORE assignment (~40% of days, audit) + slippage (edge halves @ $0.05/leg).

## Verdict: NO validated tradeable edge after correction.
A thin, real variance-risk-premium exists (sellers win ~65-70% of days, measured independently) but it does not
clear noise + real-world costs. SPY ~zero; QQQ marginal in the recent window only.

## Only remaining lead: re-test on XSP (cash-settled, European) — kills assignment AND makes settle exactly correct.
If a clean significant slippage-surviving edge appears on XSP -> forward paper-trade. Else -> honest no-trade.

Bug fixed in: premium_sell_0dte.py, iron_condor.py, condor_plan.py, em_condor.py, ema_skew_condor.py, active_mgmt.py, paper_tracker.py.
Audit scripts that reused the bug (numbers also inflated): condor_regime_audit.py, lowvix_thinness_2025_2026.py, edge_attribution_2025_2026.py, recent_ci_split_2025_2026.py.

## XSP clean re-test (2026-06-22) — CONFIRMS NO TRADE
Ran the condor on XSP (cash-settled, European → no assignment, settle correct by construction), 583 days 2024-26, conservative fills on XSP's real (wider) bid/ask. Result: **exp −0.103/sh, CI [−0.222,+0.009], NEGATIVE every year** (2024 −0.077, 2025 −0.126, 2026 −0.109). `ml/experiments/xsp_condor.py`.
- The wider XSP spread eats the thin VRP → negative. SPY/QQQ looked marginally positive ONLY because the backtest assumed penny fills AND ignored the ~40%-of-days assignment cost.
- **FINAL: NO TRADE.** The VRP is real (66% of days win) but smaller than the bid/ask cost to harvest it. Three independent looks (corrected SPY ~0, corrected QQQ marginal, XSP negative) all agree. The program is back to the honest no-trade verdict.
