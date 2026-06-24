# KILLED — Hourly Intraday Rule-Family Sweep (dollar-first)

**Date:** 2026-06-17
**Verdict:** KILL (whole family) · **Confidence grade: Kill**
**Harness:** `ml/experiments/research_program_intraday.py` (real SPY/QQQ/IWM hourly RTH bars, 10,566 bars/ticker, 2019-06 → 2026-06)

---

## 1. Strategy name
Hourly intraday deterministic rule-families — 9 archetypes × 2 horizons (3h ≈ half session, 6h ≈ 1 session).

## 2. Plain-English thesis
The 15 classic intraday setups (pullback-continuation, mean-reversion, gap continuation/fade, volatility-contraction-expansion, inside-bar continuation, breakout-after-compression, regime-conditioned dip) should each produce a positive **dollar** edge on liquid index ETFs if they capture anything real. Test each on its own, labeled by the actual money made holding to a fixed horizon — not by a small-target/big-stop bracket that manufactures a high win rate.

## 3. Timeframe tested
**1-hour** (this iteration). 1m / 5m / 15m / 4h queued for later loop iterations.

## 4. Tickers tested
SPY, QQQ, IWM (pooled + per-ticker; SPY-alone checked in grade).

## 5–9. Entry / exit / stop / target / time-exit rules
- **Entry:** archetype mask fires at bar close (e.g. `6_meanrev_extreme` = deep RSI/z-score oversold; `4a_gap_continuation` = gap in trend direction; `2_volcontract_expand` = NR/BB-squeeze then range expansion; full masks in `research_program.strategies`).
- **Exit / time-exit:** hold to horizon H (3 or 6 hourly bars), exit at that bar's close. **No bracket.** Net return = `(close[t+H] − open[t+1]) / open[t+1] − 5bp`.
- **Stop / target:** *intentionally none* — the whole point is to measure the unbracketed dollar distribution. (The bracketed variants are the killed illusion; see Lesson.)

## 10–16. Results (net of 5bp round-trip)

Best cells by expectancy (all 18 cells graded **Kill**):

| Strategy | H | n | Win | avgW | avgL | PF | exp/trade | drift | nullP | SPY exp | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1_dip_uptrend | 6h | 815 | 57% | +0.83% | −0.91% | 1.24 | **+0.09%** | +0.01% | 0.033 | +0.05% | does not beat B&H/drift |
| 6_meanrev_extreme | 6h | 1841 | 56% | +1.05% | −1.16% | 1.14 | +0.07% | +0.01% | 0.021 | +0.06% | does not beat B&H/drift |
| 4a_gap_continuation | 6h | 1338 | 54% | +0.82% | −0.86% | 1.13 | +0.05% | +0.01% | 0.096 | −0.00% | does not beat B&H/drift |
| 4b_gap_fade_long | 6h | 762 | 53% | +0.94% | −0.98% | 1.07 | +0.03% | +0.01% | 0.300 | +0.07% | does not beat B&H/drift |
| 8_regime_dip_calm | 6h | 1022 | 54% | +0.80% | −0.89% | 1.06 | +0.03% | +0.01% | 0.300 | +0.04% | does not beat B&H/drift |
| 6_meanrev_extreme | 3h | 1841 | 51% | +0.61% | −0.59% | 1.09 | +0.03% | −0.03% | 0.007 | −0.01% | does not beat B&H/drift |
| 2_volcontract_expand | 6h | 2396 | 51% | +0.77% | −0.86% | 0.95 | −0.02% | +0.01% | 0.848 | −0.00% | exp ≤ 0 net cost |
| 5_pullback_strength | 6h | 2699 | 51% | +0.71% | −0.78% | 0.94 | −0.02% | +0.01% | 0.883 | −0.03% | exp ≤ 0 net cost |
| 3_inside_bar_cont | 6h | 1356 | 51% | +0.71% | −0.79% | 0.93 | −0.03% | +0.01% | 0.823 | −0.02% | exp ≤ 0 net cost |
| 7_breakout_compression | 6h | 1202 | 53% | +0.62% | −0.75% | 0.92 | −0.03% | +0.01% | 0.812 | −0.02% | exp ≤ 0 net cost |
| *(remaining 8 cells, all H3/H6)* | | | 49–52% | | | 0.79–0.99 | **−0.01% to −0.05%** | | 0.21–0.94 | | exp ≤ 0 net cost |

- **Win rate:** 49–57% across all 18 cells. **Never approaches the 75–85% mission target.**
- **Profit factor:** 0.79–1.24.
- **Max drawdown:** measured per cell (`RP.maxdd`); not the binding gate — everything died earlier.
- **Average hold time:** 3 or 6 hourly bars (≈ half / one RTH session).

## 17–19. Time-of-day
Not isolated this pass; the binding failure (expectancy ≤ drift) is timeframe-wide, so time-of-day slicing can't rescue a family with no aggregate edge.

## 20–21. Cost / slippage
5 bp round-trip applied to every trade (conservative shares baseline). No edge survives even this single conservative cost; heavier slippage only widens the gap.

## 22. Buy-and-hold comparison — **THE KILL**
Same-window drift (`hold_to_h` on *all* bars) = +0.007%/trade (H6) / −0.026%/trade (H3). The two positive-expectancy cells (1_dip_uptrend +0.09%, 6_meanrev_extreme +0.07%) **do not clear drift with the day-block bootstrap CI lower bound > 0** → fail "beats buy-and-hold over identical windows."

## 23. Random-entry comparison
`6_meanrev_extreme` H3 (nullP 0.007) and `1_dip_uptrend` H6 (nullP 0.033) beat the random-entry null — but still fail the drift/B&H gate, so the apparent edge is **selection drift**, not timing.

## 24–25. Year / per-ticker
Folded into grading (`year_ok`, `ticker_ok`): no cell reached these gates because all died at expectancy/B&H first.

## 26. Parameter stability
Not the binding constraint — a family with ~0% aggregate dollar edge has nothing to be robust *about*.

## 27. Final verdict
**KILL — all 18 hourly cells.** No Tradeable, no Watchlist.

## 28. Final confidence grade
**Kill.**

---

## Lesson learned (the central one)
`ml/experiments/artifacts/confluence_intraday_walkforward.csv` shows the *same* archetypes at **86–90% win rate** — but every one uses `tp=0.5 sl=2.0` (target 0.5 ATR, stop 2.0 ATR). That is **bracket geometry**: a small target hit often + a big stop hit rarely manufactures a high win rate while the rare big losses eat the expectancy. Measured honestly as **hold-to-horizon dollars net of 5bp**, win rate collapses to 49–57% and expectancy ≤ drift.

**High win rate ≠ edge. Dollars are the only judge.** This reproduces and generalizes the prior single-signal findings (`intraday-oversold-bracket-illusion`, `gap-fade-caps-69pct`) across the *entire* deterministic rule family on the hourly timeframe.

**Next loop iterations:** descend to 5m / 15m opening-range + VWAP structures and 4h same-day-vs-overnight — but apply the *identical* dollar-first labeling. Do **not** re-introduce brackets to chase win rate.
