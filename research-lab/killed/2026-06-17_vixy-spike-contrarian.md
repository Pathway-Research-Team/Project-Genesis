# VIX-Spike Contrarian (VIXY-conditioned long / intermarket)

**Verdict: KILL** (pre-registered config fails random-entry; unstable; catastrophic tail) · Tested 2026-06-17 · Research-Lab iteration (intermarket / vol-conditioned — genuinely new mechanism)

## Strategy
- **Plain-English thesis:** the popular retail belief "when fear (VIX) spikes, buy the dip." Use the tradeable vol proxy **VIXY** as an *external* signal: when VIXY jumps hard in a day (fear spike), go long SPY/QQQ/IWM expecting an oversold bounce.
- **Markets:** SPY, QQQ, IWM (VIXY as conditioning signal)
- **Timeframe:** daily (vol spikes are daily events; intraday space already dead)
- **Entry rule:** buy at the close of a day where VIXY 1-day return ≥ threshold
- **Exit rule:** hold N days, exit at close · **Stop/Target:** none · **Time-exit:** close of day t+N
- **Primary (pre-registered):** threshold +10% VIXY, hold 5 days

## Results (primary: +10% spike, hold 5d, net 5bp)
- **Number of trades:** 308 pooled (SPY 103, QQQ 102, IWM 103), 2011–2026
- **Win rate:** 62.0% pooled (SPY 61.2%, QQQ 65.7%, IWM 59.2%)
- **Average win:** +2.52% · **Average loss:** −3.71% (pooled) — large both ways
- **Profit factor:** 1.11 pooled (SPY 1.14, QQQ 1.48, IWM 0.87)
- **Expectancy/trade (net 5bp):** +0.156% pooled, day-block CI95 **[−0.358%, +0.636%] SPANS 0**; SPY +0.165% (CI spans 0), QQQ +0.552% (CI spans 0), **IWM −0.246% (negative)**
- **Max drawdown:** **−70.4% pooled** (catastrophic — fires hardest in real crashes)
- **Cost/slippage:** 5bp round-trip/trade; daily close-to-close; VIXY adjusted-close (split-handled), no dividends
- **Buy-and-hold / random-entry comparison (DECISIVE):** vs a random day held the same N — **pooled p=0.691 (FAILS); SPY p=0.580, QQQ p=0.179, IWM p=0.921.** The spike does NOT beat a random day's forward 5-day return
- **Year-by-year:** 13/16 years positive BUT the **real-crash years are negative — 2020 −3.09% (n=51), 2022 −1.60% (n=30)** — the tail years (when the signal fires most) lose the most. Pennies-in-front-of-a-steamroller
- **Per-ticker:** SPY/QQQ not significant, IWM negative — no clean single-ticker survivor
- **Parameter stability (FAILS):** sign and significance flip across the threshold grid — +5% cells significant-positive (p≈0.00), +10% not significant (p=0.61–0.67), **+15% significantly NEGATIVE (p≈0.99, exp −0.36% to −0.49%)**, +20% mixed. The "significant" cells are the **lowest threshold + longest hold** (e.g. +5%/hold10 exp +1.10%, p=0.000) = capturing more **drift** over more days, not a vol-specific edge (same artifact as turn-of-month). 20-cell grid ⇒ multiple-testing; the pre-registered cell fails

## Final verdict: KILL
- **Decisive statistic:** pre-registered primary (+10%, 5d) fails the random-entry null at **p=0.69** with a **−70% max drawdown**; the only "significant" cells are long-hold drift-capture and flip sign across the neighborhood.
- **Why it failed:** "buy the VIX spike" is a fragile, tail-heavy **rediscovery of the dip-in-uptrend drift** through a noisier external (VIXY) lens — but *without* the uptrend filter, so it buys real crashes and blows up (−70% DD, negative 2020/2022). An external vol signal adds noise + catastrophic tail risk, not edge, over the existing price-based dip signal.
- **Lesson learned:** (1) judge the PRE-REGISTERED config — a threshold/hold grid manufactures false significance. (2) Longer-hold "significance" vs a random-day null is drift, not signal — match hold length and check stability. (3) A vol-spike long is strictly dominated by the existing **[dip-in-uptrend]** watchlist item (which has an uptrend filter, p=0.0002, no crash-tail). Don't re-test VIX/VIXY-spike contrarian on these ETFs.

## Artifacts
- Script: `ml/experiments/vixy_spike_meanrev_20260617.py` (fetches VIXY daily via Polygon)
