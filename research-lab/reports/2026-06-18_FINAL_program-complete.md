# FINAL REPORT — Research Lab Program Complete
### 2026-06-18 · Verdict: NO tradeable intraday edge; search space exhausted

**Mission:** find a tradeable intraday strategy with 75–85%+ win rate AND positive expectancy after costs that beats a fair benchmark, on SPY/QQQ/IWM. This supersedes the 2026-06-17 interim final report by adding the options pivot and the full team-review phase.

## What was tested (exhaustive)
- **All 15 deterministic price-action archetypes** (ORB, ORF, VWAP reclaim/reject, inside-bar/NR, gap continuation/fade, oversold/overbought, breakout-after-compression, pullback, late-day continuation, failed-breakout reversal) — every one a coin flip net cost (win ~42–57%, random-null p≈0.5–1.0).
- **All 5 timeframes** 1m/5m/15m/1h/4h — 1m auto-kills on overtrading; none escape.
- **Cross-sectional & structural variants** — relative-value/dispersion, regime-conditioned ORB, turn-of-month, VIX-spike contrarian, multi-timeframe momentum confluence (reverts), order-flow imbalance (weak reversion, too small).
- **Three asset classes** — equity indices, sectors, bonds (TLT), gold (GLD): the overnight effect is equity-specific; no optional ticker has a tradeable intraday leg.
- **Options (real Theta data)** — buying to scalp (+10% bracket = illusion; straddle = lottery) loses structurally; selling premium (credit spread) is marginally positive but thin/fragile.
- **Full adversarial team re-review (2026-06-18)** — edge-prosecutor + inventor + portfolio-risk-architect ranked the corpus; all 6 ranked opportunities backtested in order. All killed, near-miss, or off-mission.

## The unifying truth
On SPY/QQQ/IWM, after real transaction costs, **intraday direction is a coin flip at every timeframe and in every form** (chart signals IC≈0; momentum confluence and order flow weakly REVERT but far too small to trade). The market premium accrues **overnight**, not intraday. High win rates seen (65–91%) are bracket geometry or the seller's variance premium — neither beats cost honestly. The market maker collects the spread.

## What is genuinely real (all off-mission or unproven)
| Effect | Status | Why not the mission |
|--------|--------|---------------------|
| **Overnight hold** (close→open) | REAL, modest | +5–8%/yr @1–2bp, ~55% win, half the drawdown of B&H; cost-fragile (neg @5bp); 55% win ≠ 75–85%; it's overnight, not intraday; beta-timing not alpha |
| **Premium-selling** (0DTE put credit spread, 1.25× stop) | NEAR-MISS | +$6/spread, 73% win, positive 4/5 yrs — but CI touches 0, negative in 2024, large tail; the "high-win small-win large-loss" profile the mission rejects |
| **Dip-in-uptrend** (daily) | REAL entry edge | +0.8%/trade vs random; off intraday mission |
| **V6 ML extreme-bucket** | REAL, uncertified | ~81–90% OOS on traded target; needs ~1yr live data; the ONLY thing that's reached the 75–85% zone |

## Team-review ranked list — all backtested, all resolved (2026-06-18)
1. Gamma-pinning reversion → KILL (range predictable, not directionally tradeable; full 950-day sample)
2. Order-flow direction (+ exec lag) → KILL (real but ~0.01% move)
3. Overnight vol-targeting → cuts drawdown, Sharpe gain not significant; overnight stays modest
4. Premium-selling salvage → NEAR-MISS (above)
5. Lead-lag SPY/QQQ→IWM feature → KILL (the "+0.033" was a same-bar artifact; point-in-time ≈0, sign-flips)
6. Portfolio combination → NO-GO ($1k too small; sleeves co-move in bear years)

## Recommendation / decision (the search cannot proceed without one of these)
1. **Paper-track the premium-selling near-miss** (1.25× stop, ~73% win) as a live, honestly-labeled experiment.
2. **Pursue the ML track** — the V6 extreme-bucket is the only approach in the target win-rate zone; make it honest (fix the known weight leak, re-gate the traded target) and improve it. This is a model project, not a rule search.
3. **Accept the conclusion**: no easy intraday edge; the honest portfolio is overnight beta as the spine + a small premium sleeve (≥$5k accounts), modest risk-adjusted returns.
4. **Acquire new data** (full options order-flow / dealer-positioning feeds) — the only thing that re-opens the deterministic rule search.

**The deterministic intraday rule search is exhausted and honestly closed. Re-opening requires new data or a switch to the ML/options-income track — a decision, not another backtest.**
