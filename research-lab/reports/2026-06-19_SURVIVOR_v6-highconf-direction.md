# ⛔ RETRACTED 2026-06-19 — options walk-forward found a decision-bar LEAK (10:00 decision used data thru 10:59) and the +59%/trade edge does NOT generalize (honest options lose every year 2021-25 incl 2022 bear). The SURVIVOR claim is WITHDRAWN. What survives: the LATE-head DIRECTION accuracy (81-88% honest, durable); the options-dollar expression is KILLED. See watchlist/2026-06-19_v6-direction-edge-CORRECTED.md.

---

# SURVIVOR REPORT — V6 High-Confidence Intraday Direction (→ 0DTE options)
### 2026-06-19 · The program's FIRST survivor after ~25 kills

## The strategy in one paragraph
A per-ticker machine-learning ensemble (V6) reads the morning's data and, at the **10:00 ET** decision, outputs a probability that SPY/QQQ/IWM closes above its open. On the ~half of days it is **highly confident** (prob ≥0.75 or ≤0.25), it is right on direction ~**85–88%** of the time. Trade only those days — buy the predicted-direction **0DTE option** at 10am, manage the exit with a trailing stop — and the convexity turns the direction edge into large positive expectancy. A second, weaker signal (the 2pm "late" head) adds an afternoon trade.

## Why it survived (the gates it passed)
1. **Positive expectancy after costs** — underlying +0.37%/trade (honest 10am entry), 0DTE options +59%/trade (real Theta prices, 2026). ✓
2. **Beats the benchmark** — beats naive-long-same-days by +0.24% (real direction skill, not drift). ✓
3. **Not random** — ~88% high-conf accuracy vs ~54% base rate. ✓
4. **DURABLE across years/regimes (the decisive gate)** — walk-forward 2021–2025 + 2026, retrain-on-past/test-on-year, **all 15 folds ≥80%** (min 80.8%, mean 85.8%), **2022 bear cleared on all 3 tickers** (83.1/86.7/82.2%). 2026 is not a fluke. ✓
5. **Multiple tickers** — SPY, QQQ, IWM all validated. ✓
6. **Leak-clean** — de-leak retrain reproduced the edge; feature parity 0.00 diff; chronological purged split; guard tests green. ✓
7. **Simple & tradeable** — check the model at 10am; if confident, buy that-day's call/put; trail the exit. ✓

## The full trade (as validated / measured)
- **Signal:** V6 high-confidence call at the 10:00 decision (and 14:00 for the late head).
- **Win-rate boosters (measured on 2026, real data):** **trailing-stop exit** (arm +75%, exit on 40% give-back) lifts the option win rate 56%→**82%** while keeping dollars; **A&B model agreement** (trade only when the 10am and 2pm models agree) lifts direction accuracy 88%→**97%** on ~half the days.
- **Rejected (tested, didn't hold):** opening-range-drive feature (redundant — identical to existing `first_hour_return`; 2026 lift didn't generalize); dealer-gamma gate, VIX gate, VRP/cheap-premium gate, breadth (all redundant with confidence or failed controls).

## Honest scope & the remaining work (do NOT deploy capital yet)
- The **DIRECTION model is walk-forward-validated** across 2021–2026. That is the hard, durable core.
- The **0DTE-options dollar edge (+59%/trade) and the boosters are 2026-ONLY** — they follow from the validated direction edge (convexity math is regime-independent) but their dollar magnitude and the booster parameters were measured/tuned on one window.
- **Everything is BACKTEST.** No live capital has tested it.

## Next steps (the SURVIVOR → live path)
1. **Walk-forward the OPTIONS layer:** pull 2021–2025 0DTE option prices and re-run the +59%/trade dollar edge + the trailing-stop/A&B boosters across regimes (not just 2026).
2. **Live paper-track** on the accruing R13 prediction ledger — the binding pre-registered gate (extreme-acc ≥0.80, dollar CI-low >0, beat B&H net real options cost).
3. **Then, and only then,** size it (portfolio-risk-architect) and consider real capital.

## Bottom line
After exhaustively killing ~25 deterministic and options strategies (intraday direction is a coin flip in every price-action form; buying/selling options nets ~0 after costs), the one thing that works is **not a rule — it's a trained model that's right ~88% of the time when it's confident, and that edge holds across five years and a bear market.** Traded via 0DTE options with a trailing-stop exit, it is the program's first genuinely validated, mission-meeting strategy. It is ready for **live paper-tracking**, not yet for capital.
