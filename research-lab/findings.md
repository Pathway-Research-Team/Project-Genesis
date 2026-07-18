# Research Lab Findings

Mission: find a tradeable intraday strategy with **75–85%+ win rate AND positive expectancy after costs that beats a fair benchmark.** Win rate alone is rejected. Dollars are the only judge.

Tickers: SPY, QQQ, IWM (+optional DIA/XLK/XLF/XLE/TLT/GLD). Timeframes: 1m / 5m / 15m / 1h / 4h, each tested separately.
Data: real Polygon minute bars (SPY/QQQ/IWM, 2019-06 → 2026-06) cached in `ml/experiments/.cache/`; hourly battery in `research_program_intraday.py`.

**Operating rule: if it works, test it harder. If it fails, document the exact failing gate and move on. A clean "no trade" beats a weak system.**

---

## TEAM REVIEW (2026-06-18) — ranked opportunities, backtested in order
Three research-desk agents (edge-prosecutor, inventor, portfolio-risk-architect) reviewed the whole corpus and produced a consensus ranked list; each runnable item was then backtested:
1. **Gamma-PINNING conditional reversion** (mission-aligned, full 950-day sample) → **KILL.** Range-compression mechanism is real & monotone (pos-gamma calmer) but reversion is refuted (T3 corr +0.05 wrong sign; no fade-cell CI excludes 0; OOS fails). Vol is predictable, not directionally tradeable. Gamma active-test moved to killed.
2. **Order-flow direction + 1-bar execution-lag control** → **KILL.** IC −0.07→−0.05 lagged (persists, not pure bounce) but forward move ~0.005–0.01%, no decile CI excludes 0 — real signal, far too small to trade.
3. **Overnight vol-targeting** → overnight real-but-modest (Sharpe 0.64 @1bp, maxDD −29%; negative @5bp); vol-targeting cuts maxDD to −19% but ΔSharpe CI [−0.19,+0.31] spans 0 (not significant). Stays modest cost-fragile WATCHLIST spine.
4. **Premium-selling salvage (tighter stop)** → **NEAR-MISS, no greenlight.** 1.25× stop = +$6/spread, 73% win, positive 4/5 years (fixes 2022) — but 2024 stays negative and CI [−$1,+$13] still touches 0. Best premium config found; paper-track only.
5. **Lead-lag SPY/QQQ→IWM as an ML feature** → **KILL (point-in-time test, 2026-06-18).** The "+0.033 lead" was a SAME-BAR co-movement artifact. Honest point-in-time (completed bar t → predict IWM bar t+1): cross-asset IC −0.002 (≈0), incremental partial-corr beyond IWM's own AR1 = +0.011 (t=4 only from n=135k, trivially small), year-by-year sign FLIPS (−0.046 in 2024, +0.016 in 2026). Not a usable feature; a leakage trap if mis-aligned. The one "constructive" item is also a dud.
6. **Portfolio combination** → **NO-GO base case.** Sleeves diversify in calm years but co-move in bear years (2022: 22% both-lose days); premium tail + overnight gap are correlated in selloffs; $1k account too small to size the premium sleeve (1 contract = −39%/day tail; 3 names = one correlated bet, −116%). Honest construction: overnight beta as the spine + tiny premium sleeve (≥$5k accounts only), accept modest risk-adjusted returns.

**Net:** the review CONFIRMS the no-trade-intraday verdict on fresh full-sample tests. No new tradeable intraday edge. The genuinely positive items are off-mission (overnight beta) or near-miss (premium-selling), and the highest-leverage *constructive* move is the lead-lag ML feature handoff. See team writeups in agent outputs; new throwaway scripts `gamma_pinning_20260618.py`, `portfolio_sleeve_corr_20260618.py`, `portfolio_kelly_tail_20260618.py`.

---

## Survivors

- **Strategy:** 0DTE SPY bull-put-spread (premium selling) — **promoted 2026-06-20** · Grade A−
  - **Timeframe:** intraday 0DTE (enter 09:45, settle 4pm) · **Ticker:** SPY · 1,032 days 2022–2026, real ThetaData 0DTE bid/ask.
  - **Win 77–84%, exp +0.10–0.15 $/sh, day-block CI excludes 0, net of conservative fills.** Positive EVERY year incl. the 2022 bear (a top year); longest losing streak 3 days; survives a synthetic 20-day max-loss catastrophe with equity still positive (defined-risk = can't blow up). **No leakage** (09:45-only entry). Real basis = **variance risk premium.** → `survivors/2026-06-20_0dte-spy-put-spread-premium.md`
  - **Next gate (before real capital):** live paper-tracking; cross-ticker (QQQ/IWM 0DTE); event-day breakout. ⚠️ It's a *risk premium* (paid for crash risk) — size for the bounded crash drawdown.
  - *Discipline note:* unlike the V6 promote→retract (a decision-bar leak), this was leak-checked before promotion.
  - **Deeper-edge round (2026-06-21):** QQQ ADDED (stronger than SPY, +0.209/sh), IWM DROPPED (CI straddles 0); SPY+QQQ portfolio ~+53%/yr @4% (in-sample). Two improvement levers tested & KILLED — vol-regime filter (selling into fear IS the edge) and active management (hold-to-close is optimal for 0DTE). Both confirm the simple strategy is robust/near-optimal. Iron condor (call side) running. Full log → `reports/2026-06-21_deeper-edge-research-log.md`. Tooling: `risk_engine.py`, `paper_tracker.py`, `premium_plan.py`, `premium_portfolio.py`.

*(V6 options strategy: briefly SURVIVOR 2026-06-19 → RETRACTED (decision-bar leak + non-generalization). See Killed.)*

---

## Watchlist

- **0DTE SPY bull-put-spread → PROMOTED to SURVIVOR 2026-06-20** (passed crash-stress + per-year). See Survivors.

*(V6 intraday strategy: briefly SURVIVOR 2026-06-19 → RETRACTED (decision-bar leak) → KILLED 2026-06-20 (durable direction accuracy not monetizable — signal traded late at the model level). See Killed.)*

- **Strategy:** Regime-gated, intraday-managed 0DTE SPY put credit spread — 2026-06-18 — **strongest candidate to date (agent-team lead)**
  - **Timeframe:** 0DTE intraday-managed · **Tickers:** SPY (QQQ/IWM pending gamma backfill) · real Theta option quotes
  - **What looked promising:** sell premium ONLY on calm days (dealer-gamma ≥0 / low prior-range — both OOS-robust range predictors), manage out at 50% credit. On a sample DELIBERATELY STUFFED with the worst days (31% down >1%), **calm days win 77–79% at breakeven-to-+$3/spread** while wild days clearly lose (−$24 to −$32, CI excludes 0) — the regime gate removes exactly the losing days. High-win "consistent base hits" profile, squarely in the 75–85% mission zone. Hold-to-expiry (unmanaged) is dead (−$90/spread on breaches); managing out + regime-gating is what works. Fills barely matter (decay-harvest, not spread-earning). → `watchlist/2026-06-18_regime-gated-managed-credit-spread.md`
  - **REPRESENTATIVE-SAMPLE RESULT (2026-06-18, CORRECTS THE ABOVE):** on a fair random 160-day sample the **regime gate is REFUTED** — calm days −$2 (managed), wild days +$9; the calm "edge" was a stuffed-sample artifact. Plain hold-to-expiry = +$13/spread, 87% win, **CI [−$2,+$28] (touches 0, not significant)**, and **negative in 2022 & 2024** (carried by calm 2025/2026); tail −$388 (~8× credit) = the "high-win tiny-wins large-losses" profile the mission rejects. **DOWNGRADED:** premium-selling is marginally positive in calm regimes only, thin/fragile/insignificant, regime gate dead. Not deployable. My prior "strongest candidate" framing was over-optimistic (stuffed sample) — corrected.

- **Strategy:** Dip-in-uptrend (daily) — STANDALONE KILLED 2026-06-20 (full gauntlet). *(moved to Killed; was the lab's last-standing "real edge")*
  - Honest D+1-open entry +0.70%/trade (the prior +0.8% was D-close basis), but **LOSES to buy-and-hold on every risk-adjusted metric** (Sharpe 0.36 vs 0.56, CAGR 2.1% vs 9.1%) AND the "+0.8% beats random uptrend day p=0.0002" was an **IID/episode-overlap ARTIFACT** — autocorrelation-honest block bootstrap p=0.22, indistinguishable from drift. Positive-dollar DRIFT, not timing skill. → `killed/2026-06-20_daily-dip-in-uptrend-standalone.md`. Only residual: unproven deployment-overlay / ML-feature.

- **Strategy:** V6 intraday model high-confidence bucket (prob≥0.75) — ML, not a deterministic rule.
  - **Timeframe:** intraday model · **Tickers:** SPY/QQQ/IWM
  - **What looked promising:** ~81–90% OOS win on the *traded* target in the extreme bucket.
  - **What is still unproven:** sample too small to certify ≥80% (need ~1yr more live data); all dollar figures are proxy (no options pricing data exists). *(carried from prior cycles)*

- **Strategy:** Overnight effect (buy MOC / sell next MOO) — intraday-vs-overnight decomposition — 2026-06-17
  - **Timeframe:** overnight hold (daily) · **Tickers:** SPY/QQQ/IWM (2010–2026, ~12,104 ticker-days)
  - **What looked promising:** the **first real positive-expectancy effect** found — overnight earns +0.040%/day (55% win, +10.7%/yr gross) vs intraday +0.017%/day; net +5–8%/yr at a realistic 1–2 bp with ~half the drawdown of B&H (−20–31% vs −42%); robust across years (13/17 +), tickers, and SMA neighborhood. **Explains all 5 intraday kills: the drift lives overnight, the session is the coin-flip leftover.**
  - **What is still unproven:** 55% win ≠ the 75–85% mission; it is *overnight* not intraday; **cost-fragile** (negative at the lab's strict 5 bp); selectivity adds no significant alpha (random-night p≥0.089 → pure beta-timing); does not beat full B&H on total return (only drawdown). → `watchlist/2026-06-17_overnight-effect-decomposition.md`
  - **Next test:** precise MOC/MOO auction-slippage model; vol-regime overlay (2022 was the only bad year) to lift risk-adjusted return.

---

## Active / In-Progress (NOT yet graded)

- **Strategy:** Gamma-regime conditioning of intraday direction (dealer GEX) — **STARTED 2026-06-17, options data now LIVE**
  - **Timeframe:** intraday 5m, 11:00→close · **Tickers:** SPY/QQQ/IWM · **Data:** Theta Data options (live) → daily dealer-GEX; no-lookahead (classify day *t* by *t−1* EOD GEX).
  - **Thesis:** dealers short gamma (neg GEX) amplify moves → day TRENDS; long gamma (pos GEX) dampen → MEAN-REVERT/PIN. First *exogenous* regime signal the lab has had. (Data-shopping-cart #1 hypothesis, unblocked.)
  - **Preliminary (PARTIAL — SPY 207 days, QQQ/IWM only 17 each; GEX backfill running to ~1000 days):** mechanism directionally present — NEG-gamma corr(morning,rest)=+0.147 (trends) vs POS-gamma +0.099. NEG-follow trade +0.039%/t, 54% win, beats its fade-control (−0.139%) — but **CI [−0.138,+0.202] spans 0 (underpowered)**, and POS-fade leg loses (pos-gamma days aren't actually mean-reverting). → `active-tests/2026-06-17_gamma-regime-conditioning.md`
  - **Pending before verdict:** finish backfill; full battery (CI excludes 0, random null, year-by-year, per-ticker QQQ/IWM must replicate, GEX-threshold neighborhood). **Provisional lean: WATCHLIST at best** (real-but-small, 54% win ≠ mission) — but earns a properly-powered test as the first exogenous signal with a positive hint. **No verdict until data complete.**

---

## Killed

- **Session 2026-07-17 (edge-search reframe → see `edge-search-ledger.md` for the full compounding meta-analysis):** stepped back from "predict SPY" to "where do real edges live." KILLED: (1) cross-sectional reversal, liquid & illiquid — cost-eaten / illiquidity-premium is compensation-not-alpha → `killed/2026-07-17_cross-sectional-reversal.md`; (2) trend-following via BOUGHT options (13-ticker, real ThetaData bid/ask, 418 trades) — puts-on-downtrends 2% win catastrophe, calls-on-uptrends positive book but −78/−92% maxDD = leverage not alpha → `killed/2026-07-17_bought-options-trend-following.md`. **VALIDATED (the one survivor of the session): trend-following / regime exit on the UNDERLYING** — SPY 200d overlay cut maxDD −56%→−19% and raised Sharpe 0.56→0.64; risk-premium/regime beats prediction. Options-data unlock: ThetaData (`thetadata` lib, `py -3`) gives real bid/ask chains for all 13 tickers.

- **Strategy:** ⭐ V6 high-confidence ML intraday DIRECTION → options/shares (the one that looked like THE survivor) — KILLED 2026-06-20
  - **Timeframe:** intraday (10:00 / 14:00 decision → close) · **Tickers:** SPY/QQQ/IWM · real Theta data, walk-forward 2021–2026
  - **The full arc:** the only approach ever in the 75–85% zone. 2026 holdout looked spectacular (+59%/trade 0DTE options, 88% direction) → briefly SURVIVOR (2026-06-19). Then the options walk-forward found a **DECISION-BAR LEAK** (the "10:00 decision" used the hourly bar closing 10:59 = ~59min lookahead) → honest options LOSE every year 2021–25 incl. 2022 bear; +59%/82%-trailing/97%-A&B were leaky-2026 artifacts → RETRACTED. Final honest UNDERLYING (shares, no theta) test across 2021–2026 (`wf_preds_*_honest.parquet`): **direction acc 82–88% durable, but DOLLAR win ~49% and expectancy ~ZERO** (LATE pooled −0.010%/t CI [−0.035,+0.013]; negative & CI-excl-0 in 2023 & 2025; net 5bp −0.040%); does not beat always-long.
  - **Why KILLED (the mechanism):** classic signal-traded-late, now at the ML-model level. The model's target is anchored to an early reference (close>open / close>11am) and the edge is front-loaded right after it; by the honest signal/entry time (10:00 / 14:00) the move is gone and the capturable residual (entry→close) is a near-martingale (~49% dollar win despite ~84% direction acc). A model trained on the *capturable* target (close>10:00) finds ZERO high-conf days. **Accuracy is real; dollars are not — the predictable move precedes the entry.** Confirms NO-TRADE-intraday at the model level across 6 years. → `killed/2026-06-20_v6-intraday-dollar-edge-KILLED.md`. **Lessons: (1) pin the decision bar strictly before the entry clock; (2) direction accuracy ≠ dollar edge — always test the honest capturable P&L.**

- **Strategy:** ICT / Smart-Money-Concepts — Fair Value Gaps + Order Blocks + Market Bias (and their confluence) — 2026-06-18
  - **Timeframe:** 5m & 15m · **Tickers:** SPY/QQQ/IWM (8k–67k trades/variant)
  - **Why it failed:** every variant negative net 5bp hold-to-EOD — FVG −0.044%, FVG+bias −0.041%, OrderBlock −0.043%, OB+bias −0.031%, **FULL FVG+OB+bias confluence −0.031%** (15m all −0.039% to −0.060%). Win 43–47% (BELOW 50%), null p≈1.00 (no better than random). **The confluence does NOT beat the parts** — "the relationship between the three" adds nothing; bias filter only trims the loss slightly. → `killed/2026-06-18_ict-smc-fvg-orderblock-bias.md`
  - **Lesson:** FVG/OB/bias are repackaged support/resistance + trend-continuation — the same coin flip that's died ~20× here. Retail belief in them = bracket geometry (tight target/wide stop = fake high hit-rate) + cherry-picked charts. Confluence of correlated price-action is still price-action.

- **Strategy:** Option order flow (aggressive call/put buying → SPY direction) — 2026-06-18
  - **Timeframe:** 5m, full 0DTE chain · **Tickers:** SPY (40 days, ~1.5M trades/day)
  - **Why it failed:** net bullish option flow does NOT lead SPY — IC small & NEGATIVE/contrarian (−0.02 to −0.08, like equity flow); trade-with-flow deciles all CI-span-0. One fade cell (extreme premium-weighted put-buying → long) nominally significant but 1-of-~10 = expected false positive. We HAVE the data (Theta option_history_trade_quote); aggregate option flow is tested & dead. → `killed/2026-06-18_option-order-flow.md`
  - **Lesson:** option flow is another weak contrarian whisper, not a directional lead. Put-fade is a noise-candidate needing big sample + White's RC + OOS.

- **Strategy:** Options-scalping pivot — 0DTE SPY (directional +10% target AND non-directional straddle) — 2026-06-18 — **real option prices; the whole "buy options to scalp" idea**
  - **Timeframe:** intraday/0DTE · **Tickers:** SPY (real Theta 1-min option quotes, 25-day pilot)
  - **Why it failed:** cost/size were FINE ($1k fills instant, spread 0.7%), but **buying SPY options has a structural headwind = spread + theta + variance-risk-premium on coin-flip direction.** (a) **+10% directional scalp:** bracket illusion — win rate climbs to 84% as the stop widens while expectancy falls −0.96%→−5.34%/trade (16% of trades lose −88%). (b) **0DTE ATM straddle (buy vol):** median −14.9%/day, win 40%; the prior-NEG-gamma "+17.7%" mean is **one +337% day** (drop it → −3.6%). Neither overcomes the cost. → `active-tests/2026-06-17_options-scalping-pivot.md`
  - **SELL side also tested (2026-06-18):** 0DTE put credit spread (defined-risk premium selling) DOES give the high-win "base hits" profile (80–88% win) but expectancy is **negative net of real bid-ask** (−$4 to −$15/spread), even on a favorable quiet-uptrend pilot — the variance-risk-premium edge is smaller than the round-trip spread on two legs. Closest-to-viable (near-breakeven at the 0.4%-OTM strike; mid-fills could reach breakeven) but fails gate 1; needs mid-fill modeling + a large representative sample + tail management. → near-miss, KILL.
  - **Lesson:** after real bid-ask there is **no clean positive-expectancy retail options edge on SPY** — buying loses structurally (spread+theta+variance premium on coin-flip direction); selling is near-breakeven-but-negative and execution-dependent. The market maker collects the spread. Signal survey + order flow confirmed short-horizon SPY direction is unpredictable (chart IC≈0; order flow IC≈−0.07 weak reversion). Only structural positive expectancy in the whole program = the modest overnight hold (watchlist).

- **Strategy:** VIX-spike contrarian (VIXY-conditioned long / intermarket) — 2026-06-17 — **"buy the VIX spike" — fragile, tail-heavy drift rediscovery**
  - **Timeframe:** daily (vol-conditioned) · **Tickers:** SPY/QQQ/IWM, VIXY signal (2011–2026)
  - **Why it failed:** the pre-registered config (+10% VIXY spike, hold 5d) fails the random-entry null (pooled **p=0.69**, CI spans 0, IWM negative) with a **−70% max drawdown** — it fires hardest in real crashes (2020 −3.1%, 2022 −1.6%, the worst years). The threshold grid is unstable (+5% sig-positive, +10% ns, +15% sig-NEGATIVE); the only "significant" cells are long-hold drift-capture, and the whole thing is a noisier rediscovery of the dip-in-uptrend signal *without* its uptrend filter → strictly worse. → `killed/2026-06-17_vixy-spike-contrarian.md`
  - **Lesson learned:** judge the PRE-REGISTERED config (a threshold/hold grid manufactures false significance); long-hold "significance" vs a random-day null is drift; an external vol signal adds tail risk, not edge, over the price-based dip. Don't re-test VIX/VIXY-spike contrarian.

- **Strategy:** Cross-asset intraday-vs-overnight split — optional tickers DIA/XLK/XLF/XLE/TLT/GLD — 2026-06-17 — **generalization test of the one real finding; +1 real cross-asset insight**
  - **Timeframe:** daily decomposition (overnight close→open vs intraday open→close) · **Tickers:** 6 optional + SPY/QQQ/IWM (2010–2026, ~4,137 days each)
  - **Why it failed:** **no optional ticker has a positive intraday leg net of realistic cost.** TLT's +4.7%/yr gross intraday drift is a 51.9% coin flip, negative net of even 2bp (−0.0016%/day); the SPY/QQQ/XLK "POS-DRIFT?" 2bp flags are all net-5bp negative, ~54% win. Same disease: gross drift < spread, on every ticker. → `killed/2026-06-17_crossasset-overnight-intraday-split.md`
  - **Insight (the valuable part):** the **"drift lives overnight" rule is EQUITY-SPECIFIC.** All 7 equity ETFs are overnight-dominated; **TLT (bonds) REVERSES it** (overnight −3.7%/yr, intraday +4.7%/yr); GLD (gold) is overnight-dominated like equities. The NO-TRADE finding now holds across **9 tickers / 3 asset classes** — but bonds carry their (sub-cost) drift intraday, not overnight.

- **Strategy:** Turn-of-Month seasonality (calendar) — 2026-06-17 — **calendar mechanism; drift in disguise**
  - **Timeframe:** daily / multi-day window (off intraday mission) · **Tickers:** SPY/QQQ/IWM (2004–2026, 739 windows)
  - **Why it failed:** the {last 1 + first 3} TOM window is only marginally positive (pooled +0.208%/window net 5bp, CI barely >0; SPY & IWM CIs span 0, IWM total +0.8%) and **fails the random-same-length-window null on all three tickers (p=0.15–0.65)**. Expectancy rises with window *length* (more drift), not with anything TOM-specific. It captures far less than its time-in-market share of buy-and-hold.
  - **Lesson learned:** calendar windows must be benchmarked vs a *random same-length window*, not vs cash — else drift masquerades as seasonality. TOM is drift, not an edge; weaker than the overnight-effect watchlist item (which does beat its null). → `killed/2026-06-17_turn-of-month-seasonality.md`

- **Strategy:** Contraction → Straddle (non-directional long volatility) — 2026-06-17 — **non-directional frontier closed; contraction mechanism's 3rd death**
  - **Timeframe:** 5m / 15m / daily · **Tickers:** SPY/QQQ/IWM
  - **Why it failed:** modeled ATM straddle on a contraction signal (IB/NR4/NR7) lost −9% to −36% of premium per trade (PF 0.17–0.45, day-block CI excludes 0), and the signal-minus-random-entry edge was NEGATIVE with p=1.000 — a contraction bar is *by construction* a low-vol bar, and intraday vol is autocorrelated, so the forward window stays *quieter* than average. The signal is anti-predictive of the very move it must buy. Only turns positive if proxy IV is assumed ~35% overpriced (unsourced artifact). MODELED-PROXY (no real options data in-repo).
  - **Lesson learned:** contraction→expansion is real but **unmonetizable in BOTH forms** (directional breakout AND non-directional straddle) on liquid index ETFs. To trade volatility you need a signal that selects *forward* vol (not realized-low vol) AND real NBBO option pricing. → `killed/2026-06-17_contraction-straddle.md`

- **Strategy:** 1-minute timeframe (frequent mean-reversion overtrading stress + 1m ORB direction check) — 2026-06-17 — **17th intraday kill; closes the final report's last untested gap**
  - **Timeframe:** 1m · **Tickers:** SPY/QQQ/IWM (2019–2026, ~686k 1m bars/ticker)
  - **Why it failed (auto-kill, pre-registered):** (A) frequent 1m mean-reversion (every RSI<{25,30,35} bounce, exit +{5,15,30}m) — **gross ≈ 0** (+0.001% to −0.012%/t), **negative net at 2/5/10bp in all 9 cells**, win 31–42%, and overtrading is severe (5.7–31.7 trades/day; ~17/day × 5bp ≈ 85bp/day cost drag). (B) first-of-day 1m ORB stays a coin flip (49% win, −0.049%/t @5bp, null p≈1.0, all tickers negative) — direction is NOT hiding at finer resolution. → `killed/2026-06-17_1minute-timeframe-overtrading.md`
  - **Lesson:** 1m is the worst case of the unifying truth — intraday gross ≈ 0, cost decisive, frequency makes it strictly worse than coarser TFs. Auto-kill **confirmed, not assumed.** All five timeframes (1m/5m/15m/1h/4h) now formally covered; intraday discovery space exhaustively closed.

- **Strategy:** Cross-sectional relative-value / dispersion mean-reversion (SPY/QQQ/IWM) — 2026-06-17 — **16th intraday kill; first *cross-sectional* (non-directional) family**
  - **Timeframe:** 5m/15m/30m RTH, holds 5–60m · **Pairs:** QQQ-IWM (full 1,766-day 3-way overlap 2019-06→2026-06; SPY 2020–24 minute bars back-filled from Polygon), SPY-QQQ & SPY-IWM (360-day overlap, power-starved). **Did NOT use the V6 model — pure statistical RV.**
  - **Why it failed (all 4 pre-registered controls):** (1) **2-leg cost** — QQQ-IWM gross peaks +2.6bp/t, NET of 10bp = **−7.4bp/t, day-block CI95 [−10.75,−3.91]** entirely <0; SPY pairs −6 to −10bp/t. (2) **Microstructure** — gross +0.73bp@5m immediate → +0.37bp w/ 1-bar lag (p=0.044) → **GONE @15m+lag (p=0.14) / 30m+lag (p=0.77)**: it's bid-ask bounce, unexecutable. (3) **Single-ticker null** — IWM-alone gross (+3.85bp) > the whole 2-leg pair (+1.84bp), and still nets −1.15bp (NS): cross-asset plumbing adds nothing. (4) **Regime** — net negative every year 2019–26. → `killed/2026-06-17_intraday-relative-value-dispersion.md`
  - **Diagnostic that kills it up front:** corr(morning spread, Δ-to-EOD) is **+0.02 to +0.07** (continuation, not reversion). The intraday spread does not revert in dollars net of 2× spread.
  - **Lesson:** the index ETFs are arbitraged tight enough intraday that no statistical RV gap survives 2-leg cost; you pay twice the spread to bet on a sub-1bp bounce a dumber single-ticker null reproduces for free. **Constructive residue:** SPY/QQQ genuinely lead IWM by ~1 min (lag-1 corr +0.033 > IWM own AR1 +0.020) — hopeless as a trade, but a clean leakage-safe *cross-asset feature* for the IWM ML model (out of scope here; flagged for inventor/ml-engineer).

- **Strategy:** Intraday-momentum → overnight carry SELECTION EDGE ("up-by-2pm → hold overnight beats plain overnight") — 2026-06-17
  - **Timeframe:** overnight hold, 2pm entry · **Tickers:** SPY/QQQ/IWM (2019–2026). **Demoted from Watchlist after prosecution.**
  - **Why it failed:** the claim was that conditioning the overnight carry on intraday momentum adds alpha *over* plain overnight beta. Prosecuted with the pre-registered tests: (1) **White's Reality Check** (correlation-aware FWER across the 8-cell family) **p=0.132 → not significant** (Bonferroni 0.008 would pass, but RC governs for best-of-family; discrepancy flagged); (2) **out-of-sample split** — select best cell on 2019–2022 (IS edge +0.108%/t), validate on 2023–2026 → **edge collapses to +0.009%/t, CI [−0.036,+0.056], p=0.34** (vanishes OOS). Ex-2020 stays +0.043% full-period but is carried by 2019/21/22. → `killed/2026-06-17_intraday-momentum-overnight-carry.md`
  - **Lesson:** an "alpha over benchmark" resting on the best of a correlated family must clear a correlation-aware FWER test (not just Bonferroni) AND a true OOS split. This cleared neither — the discovery edge was an early-regime + selection artifact. What remains is just the plain overnight beta (still on Watchlist). Afternoon momentum adds no tradeable value over simply holding overnight.

- **Strategy:** Hourly intraday rule-family dollar sweep (9 archetypes × {3h,6h}) — 2026-06-17
  - **Timeframe:** 1h · **Tickers:** SPY/QQQ/IWM (10,566 bars each, 2019–2026)
  - **Why it failed:** measured as honest hold-to-horizon **dollars** net of 5bp, 0/18 cells graded Tradeable/Watchlist. Win rates 49–57% (never near 75–85%); best two positive-expectancy cells (dip-uptrend +0.09%/t, meanrev-extreme +0.07%/t) **fail to beat same-window drift / buy-and-hold** with day-block bootstrap CI. → `killed/2026-06-17_hourly-intraday-rulefamily-dollar-sweep.md`
  - **Lesson:** the 86–90% win rates in `confluence_intraday_walkforward.csv` are `tp=0.5 sl=2.0` **bracket geometry**, not edge. High win rate ≠ edge.

- **Strategy:** Gap-fade intraday (OGF) on SPY/QQQ/IWM — *(prior cycle)*
  - **Why it failed:** deterministic price-action gap fade tops out ~69% net win; can't reach the 80% mission and doesn't clear costs as a tradeable dollar edge.
  - **Lesson:** deterministic price-action rules cap well below the mission; the calibrated extreme-bucket ML approach is the only path that's reached the target zone.

- **Strategy:** Intraday oversold bracket (hourly RSI<30 & ADX>25, "86.9% win") — *(prior cycle)*
  - **Why it failed:** bracket geometry, not dollars — buy-and-hold beats the bracket net of 5bp (paired CI excludes 0); ADX gate inert. Only the oversold *entry timing* is real (beats random p=0.0005), but not as a tradeable bracket.
  - **Lesson:** never judge an intraday setup by its bracket win rate; relabel as hold-to-horizon dollars first.

- **Strategy:** 5m Opening Range Breakout (ORB) & Opening Range Failure (ORF) — 2026-06-17
  - **Timeframe:** 5m · **Tickers:** SPY/QQQ/IWM (2019–2026, ~137k 5m bars/ticker; 3,049–5,265 trades/cell)
  - **Why it failed:** hold-to-EOD **dollars** net of 5bp are **negative in all 4 cells** (breakout/failure × 15m/30m OR): exp/t −0.034% to −0.056%, PF 0.84–0.91, win 43–50%. Breakout direction is ~50/50 with avgW≈avgL and **random-entry null p≈1.0** → zero directional information. Per-ticker all negative (incl. SPY alone); 95% day-block CI entirely below 0. Strong-breakout buffer (0.1–1.0× OR range) and volume-confirmed breakout do not flip it positive. → `killed/2026-06-17_5m-opening-range-breakout-failure.md`
  - **Lesson:** the naked 5m opening-range break on liquid index ETFs is a symmetric coin flip that bleeds the spread; high trade frequency makes cost decisive. A bracket would only manufacture a fake high win rate — KILL at gate 1.

- **Strategy:** VWAP reclaim/loss continuation & VWAP support-bounce/rejection (5m & 15m) — 2026-06-17
  - **Timeframe:** 5m & 15m · **Tickers:** SPY/QQQ/IWM (2019–2026; 3,831–4,763 trades/cell)
  - **Why it failed:** all **8 cells** (reclaim-long/loss-short/support-long/reject-short × 5m/15m) negative hold-to-EOD expectancy net 5bp (−0.034% to −0.070%/t), PF 0.80–0.90, win 43–51%. Shorts are *worse than random* (null p=1.00, fighting upward drift); longs faintly beat a random long entry (−0.034% vs −0.044% drift, null p 0.18–0.40) but still **lose after cost**. Per-ticker all negative incl. SPY alone; negative every year. → `killed/2026-06-17_vwap-reclaim-rejection-5m-15m.md`
  - **Lesson:** VWAP timing on index ETFs is at most a non-significant long-entry tilt, not a dollar edge; shorting loses to drift. Judge by dollars vs same-window drift, never bracket win-rate.

- **Strategy:** Inside-bar & NR7 continuation (volatility contraction→expansion), 15m & 5m, ±trend filter — 2026-06-17
  - **Timeframe:** 15m & 5m · **Tickers:** SPY/QQQ/IWM (2019–2026; 2,410–5,298 trades/cell)
  - **Why it failed:** all **8 cells** negative hold-to-EOD expectancy net 5bp (−0.026% to −0.048%/t), PF 0.80–0.91, win 45–50%. **Mechanism is real** (76–86% of breakout bars expanded vs the contraction bar) but **direction-agnostic** → ~50% coin flip. Raw null p≈1.00; trend filter improves to p 0.88–0.99 (faint, non-significant, still negative). Per-ticker all negative incl. SPY; no year carries it. → `killed/2026-06-17_inside-bar-nr7-continuation.md`
  - **Lesson:** contraction→expansion predicts *that* a move comes, not *which way*; to exploit it you'd monetize the volatility itself (non-directional/options), not bet the breakout direction. 3rd price-action archetype to die identically — intraday *direction* on index ETFs is ~random and drift < spread.

- **Strategy:** Intraday oversold mean-reversion **snapback to VWAP** (5m & 15m, bracket vs hold-to-EOD) — 2026-06-17
  - **Timeframe:** 5m & 15m · **Tickers:** SPY/QQQ/IWM (2019–2026; 1,438–4,277 trades/cell)
  - **Why it failed:** the family that *can* legitimately show a high win rate does — **D1.0-5m bracket wins 65%** — yet **loses −0.050%/t** (avgW +0.15% vs avgL −0.43%, PF 0.67, −88% maxDD, −2.5% loss tail). All 7 cells negative net 5bp; nullP 0.38–0.99. **Illusion test (bracket exp − paired-hold-to-EOD from SAME entries) CI straddles 0 everywhere** → the small target adds nothing, only converts big-win/48% into tiny-win/65% with the same negative dollars. Shrinking the target toward an 80% win rate cannot create dollars. → `killed/2026-06-17_intraday-oversold-snapback-vwap.md`
  - **Lesson:** the mission's "small target + large stop" rejection rule, captured live. Oversold *entry timing* (real in the hourly RSI study) does not survive into intraday dollars at 5m/15m — the snapback is smaller than spread + rare adverse continuations. **Win rate ≠ edge; the paired-EOD diff CI is the honest judge, and it's ~0.**

- **Strategy:** Late-day / power-hour continuation (INTRADAY, exit at close) — 2026-06-17
  - **Timeframe:** 5m, decision 14:00–15:30 ET · **Tickers:** SPY/QQQ/IWM (2019–2026; 2,745–5,248 trades/cell)
  - **Why it failed:** every intraday (close-exit) cell negative net 5bp (exp −0.030% to −0.053%, PF 0.56–0.84, win 40–47%). Long+short cells have **nullP = 1.000** → continuation into the close is *worse than random* (afternoon mildly mean-reverts into the bell). The later the decision time, the worse (15:30 PF 0.56). 5th intraday directional archetype to die. → `killed/2026-06-17_lateday-continuation-intraday.md`
  - **Lesson:** the afternoon's predictive content is about the **overnight** move, not the rest of the session — the *same* signal flips positive only when held overnight (→ watchlist). Intraday-exit late-day momentum is dead.

- **Strategy:** Regime-conditioned ORB (the "trend-day catalyst" rescue) — 2026-06-17
  - **Timeframe:** 5m / 15m-OR · **Tickers:** SPY/QQQ/IWM (2019–2026; 5,265 breakout trades)
  - **Why it failed:** bucketing ORB by opening-range expansion and gap magnitude (terciles), **no bucket flips positive** (CI excludes 0). The HIGH-vol (exp −0.108%, CI [−0.183,−0.040]) and HIGH-gap (−0.088%, CI [−0.161,−0.017]) buckets are significantly **negative** — the *reverse* of the catalyst thesis (extended opens mean-revert). Per-ticker HIGH bucket: SPY/IWM CI below 0, QQQ straddles. Fading it is gross-positive but cost-eaten (CI straddles 0). → `killed/2026-06-17_regime-conditioned-orb.md`
  - **Lesson:** intraday direction is **not hiding inside a vol regime — it is absent** (mildly anti-predictive in high vol). Closes the last serious intraday-directional lead. Conditioning only added value on the *overnight* segment.

- **Strategy:** Reversal after failed breakdown/breakout off prior-day levels (spring / stop-run) — 2026-06-17
  - **Timeframe:** 5m & 15m · **Tickers:** SPY/QQQ/IWM (2019–2026; 1,423–1,787 trades/cell)
  - **Why it failed:** all 8 cells negative net 5bp intraday (long exp −0.048/−0.054%, win 47%, nullP 0.61–0.71; short exp −0.030/−0.046%, **nullP 1.000** = worse than random, fights drift). Overnight cross-check: long version only ~breakeven (+0.002–0.005%) and **fails the drift/B&H gate** (does not beat holding overnight, unlike the late-day carry). → `killed/2026-06-17_failed-breakout-reversal.md`
  - **Lesson:** stop-run reversal structure is no better than continuation or oversold — all coin flips net of cost. **Archetype #15 covered → every classic intraday setup on the list is now tested directly or by equivalent, and all die.**

---

## Test queue (next loop iterations)
1. ~~**5m** opening-range breakout / opening-range failure~~ — **KILLED 2026-06-17** (gate 1, neg expectancy, null p≈1.0).
2. ~~**5m / 15m** VWAP reclaim continuation & VWAP rejection~~ — **KILLED 2026-06-17** (gate 1, all 8 cells neg expectancy; shorts worse-than-random).
3. ~~**15m** inside-bar / NR continuation~~ — **KILLED 2026-06-17** (gate 1; expansion real but direction-agnostic).
4. **1m** — strict: must survive realistic spread+slippage+overtrading or auto-kill.
5. ~~**4h / overnight-hold** — does carrying overnight help?~~ — **DONE 2026-06-17 → WATCHLIST** (overnight effect: the drift lives overnight, +5–8%/yr @1–2bp, but 55% win, cost-fragile, beta-timing). The decisive reframing: any intraday strategy must beat "just hold overnight."
6. Re-test any positive cell with **bracketed vs unbracketed** side-by-side to expose geometry every time.

### Strategic note (after 5 directional kills — 2026-06-17)
Meta-pattern: ORB, VWAP, inside-bar/NR7, oversold-snapback, AND late-day continuation all died **identically** —
intraday *direction* on SPY/QQQ/IWM is ~random (win ~50%, avgW≈avgL, null p≈1.0) and the only persistent thing
(drift) is smaller than the 5bp spread. Late-day continuation was even *anti*-predictive intraday (null p=1.0).
**Naked directional price-action on index ETFs is exhausted — 5/5 archetypes dead. Stop adding them.**
The structural reason is now established: **the premium lives overnight, not intraday.** Two overnight results on
the watchlist (plain overnight effect; intraday-momentum→overnight carry, which beats unconditional overnight).
The honest standing conclusion for the *mission as written* (75–85% win INTRADAY, beats B&H net cost): **NO TRADE** —
no naked-directional intraday strategy survives. Remaining unkilled directions:
  - ~~**Intraday mean-reversion with a SMALL target** (oversold snapback to VWAP)~~ — **TESTED & KILLED 2026-06-17.**
    Bracket hit 65% win but −0.050%/t (illusion confirmed: paired-EOD diff CI ~0). The small-target family is
    spent as a *standalone directional* play. Remaining mean-reversion hope = condition on regime (next bullet).
  - ~~**Regime/time-of-day conditioning**~~ — **TESTED & KILLED 2026-06-17.** ORB bucketed by opening-range
    expansion and gap magnitude: NO bucket flips positive (CI excludes 0); the HIGH-vol/HIGH-gap buckets are
    significantly *negative* (extended opens mean-revert — the reverse of the catalyst thesis). Fading the
    high-vol breakout is gross-positive but cost-eaten (CI straddles 0). → `killed/2026-06-17_regime-conditioned-orb.md`.
    **Direction is not hiding inside a vol regime — it is absent.** This was the last serious intraday-directional hope.
  - **Non-directional exploitation of the confirmed contraction→expansion mechanism** (straddle-like),
    acknowledging the no-options-data caveat (dollar figures would be proxy only).

### Reframing (after the overnight result — 2026-06-17)
The overnight decomposition is the most important finding so far: **~2/3 of the index equity premium accrues
overnight; the intraday session is a coin flip.** This is the *structural* reason the 5 directional/mean-rev
intraday tests all died. Implications for the remaining queue:
  - The honest **null model** for ANY intraday strategy is no longer "random entry / drift" alone — it is
    **"just hold overnight"** (+10.7%/yr gross, half the drawdown of B&H). An intraday edge must beat that.
  - Pure intraday *directional* edge on SPY/QQQ/IWM is structurally near-zero. The only remaining intraday
    hopes are (a) regime/vol-conditioned timing, (b) non-directional volatility capture, (c) the V6 ML
    extreme-bucket (already on watchlist) — NOT more deterministic price-action rules.
  - Overnight-effect follow-ups (auction-slippage model, vol-regime overlay) are higher-value than #4 (1m),
    which is almost certain to auto-kill on overtrading given everything above.
