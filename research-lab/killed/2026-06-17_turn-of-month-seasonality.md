# Turn-of-Month (TOM) Seasonality

**Verdict: KILL** (failed random-entry / benchmark gate) · Tested 2026-06-17 · Research-Lab iteration (calendar mechanism — genuinely new, non-redundant)

## Strategy
- **Plain-English thesis:** equities are reputedly strong in the window {last N1 trading days of a month + first N2 of the next} due to month-end fund inflows (pension/401k). Be long only in that window, flat otherwise.
- **Markets:** SPY, QQQ, IWM
- **Timeframe:** daily (multi-day calendar window, ~4 trading days/month) — **NOTE: off the intraday mission**, tested as a genuinely-new calendar mechanism
- **Entry rule:** open at the start of the TOM window (last N1 days of month)
- **Exit rule:** close at the end of the window (first N2 days of next month)
- **Stop/Target:** none (calendar window, hold-through)
- **Time-exit rule:** end of the TOM window
- **Primary config:** N1=1 (last day) + N2=3 (first three) = ~4-day window, ~12/year

## Results (primary 1+3 window)
- **Number of trades (windows):** 739 pooled (SPY 271, QQQ 197, IWM 271), 2004–2026
- **Win rate:** 54.7% pooled (SPY 54.2%, QQQ 54.3%, IWM 55.4%)
- **Average win:** +1.90% · **Average loss:** −1.83% (pooled)
- **Profit factor:** 1.25 pooled (SPY 1.26, QQQ 1.63, IWM 1.04)
- **Expectancy/window (net 5bp):** +0.208% pooled, day-block CI95 **[+0.007%, +0.427%]** (barely excludes 0); SPY +0.171% CI **[−0.058, +0.417] spans 0**; QQQ +0.489% CI [+0.015, +1.109]; IWM +0.041% CI **[−0.283, +0.355] spans 0** (total +0.8% over 22yr — essentially flat)
- **Max drawdown:** −29.6% pooled (IWM); SPY −15.0%, QQQ −12.3%
- **Cost assumptions:** 5bp round-trip per window (one entry+exit/month). Close-to-close, split-adjusted Polygon daily (no dividends — small consistent drag, immaterial to the verdict)
- **Slippage assumptions:** folded into the 5bp; daily liquid ETFs
- **Buy-and-hold comparison:** TOM-only captures a *tiny* fraction of B&H at 19% time-in-market — SPY 50.8% vs B&H 574.6%; QQQ 129.1% vs 1907.3%; IWM **0.8% vs 421.6%**. For SPY/IWM the TOM window is *worse* than a proportional time-slice → it does not concentrate returns
- **Random-entry comparison (DECISIVE):** vs a random same-length (~4d) long window, TOM is NOT distinguishable — **SPY p=0.327, QQQ p=0.146, IWM p=0.646** (all > 0.05). TOM mean ≈ random-window mean + noise
- **Year-by-year:** 15/23 years positive; not one-year-driven, but several clearly negative (2008 −1.23%, 2024 −0.84%, 2016/2015/2022 negative) — unstable
- **Per-ticker:** marginal on SPY (CI spans 0), only QQQ marginally clears, IWM flat/zero
- **Parameter stability:** every {N1,N2} config is mildly positive — BUT expectancy rises monotonically with window *length* (6-day N1=3,N2=3 → +0.465%/window, +1997% total) because a longer long-window captures more **drift**, not more TOM-effect. This is the tell that it's drift, not seasonality

## Final verdict: KILL
- **Decisive statistic:** fails the random-window null on all three tickers (p = 0.15–0.65). The +0.17–0.49% is the market's baseline drift over any multi-day long window, not a month-end calendar effect.
- **Why it failed:** the same structural truth as every other kill — the only persistent thing is drift, and it isn't large or special enough to time. A "documented anomaly" tested *fairly* (vs a random same-length window) is indistinguishable from just being long. Marginally positive (unlike the negative intraday kills), but not a distinct edge.
- **Lesson learned:** seasonal/calendar windows must be benchmarked against a **random same-length window**, not against cash — otherwise drift masquerades as a calendar edge. TOM does not clear that bar. (Weaker than the overnight-effect watchlist item, which *does* beat its intraday null.)

## Artifacts
- Script: `ml/experiments/turn_of_month_20260617.py`
