# KILLED — Cross-sectional short-term reversal (liquid AND illiquid) — 2026-07-17

**Strategy:** Market-neutral short-term reversal — long the most-oversold names, short the most-overbought, rebalanced on trailing return. Tested two universes.

**Timeframe:** 1–20 day rank/hold · **Data:** Polygon daily, survivorship-free (grouped-daily incl. delisted).

**Why it failed:**
- **Liquid large-caps (30 names, 2003–2026):** every horizon negative net of 10bp. Real 1-day reversal exists (+3.5%/yr gross) but is 100% cost-eaten (HFT domain). Sign flips to momentum at multi-week horizons. Market-neutral construction rules out drift as the cause — it is genuinely no-alpha net of cost.
- **Tiered full US market (2018–2026, delisted included):** effect is *stronger as liquidity RISES* (gross micro +1.3% / small +9.5% / smid +18%), the OPPOSITE of the illiquidity-premium thesis. Net of realistic cost, micro = **−39%/yr (negative every year)**; only smid ($8–30M ADV) nets marginally positive (+2.8%, Sharpe 0.23), and entirely via the SHORT leg (dumping hot names) which needs borrow retail can't get.

**Lessons:**
1. The illiquidity premium is **compensation for trading cost/risk, not alpha** — harvesting it means paying the cost, netting ~0. This is *why* it persists.
2. "Trade illiquid names funds can't" **inverts** the retail edge here: the only tradeable leg is short-side, where funds (prime borrow) are advantaged.
3. Re-express every long-only "edge" market-neutral to check it isn't drift. See `edge-search-ledger.md` #1, #3.
