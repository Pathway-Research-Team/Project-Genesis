# KILLED (as an edge) — Trend-following via BOUGHT options — 2026-07-17

**Strategy:** Express the (validated) trend-following signal through long options for a buy-only account — buy calls when underlying >200d SMA, buy puts when <200d. ITM/ATM/OTM compared. 13-ticker universe (ETFs/sectors/single names).

**Timeframe:** ~90–120 DTE, ride to trend-break/roll · **Data:** ThetaData real EOD bid/ask (buy ask / sell bid), Polygon underlying for signal. 2024–2026, **418 real trades**.

**Why it failed:**
- **Puts on downtrends = catastrophe (2% win, book ×0.01–0.03).** In a bull market every sub-200d dip reversed up → buying puts fought drift + theta + variance-risk-premium at once. The symmetric short-via-puts idea is dead; the safe short-side move is CASH.
- **Calls on uptrends = positive book (ITM ×1.96 / ATM ×2.53 / OTM ×2.96) but −78% to −92% maxDD**, vs SPY buy&hold ×1.32 at ~−19% DD. Paid 4–5× the drawdown for 1.5–3× the return → **leverage, not alpha; risk-adjusted worse than buy&hold** in the most favorable (bull) 2yr window.
- **OTM = most return, most ruin:** highest book (+709% best) but median −19%, **21% near-total-loss**, −92% DD. On a non-replenishable small account, −92% ≈ wiped before the carrying jackpots arrive.

**Lessons:**
1. "Beats buy&hold on total return" is meaningless without drawdown — the −92% DD is the whole story for a small account.
2. Bought options don't add the trend edge; they amplify its whipsaw into ruin-risk. Positive-skew instrument on a 35–43%-win strategy = jackpot-dependent.
3. The validated edge lives in the UNDERLYING (−19% DD). A buy-only account's least-bad expression is low-leverage ITM calls on strong uptrends, tiny size, cash (never puts) on the short side. See `edge-search-ledger.md` #4, #6.
