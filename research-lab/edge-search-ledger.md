# Edge-Search Blind-Spot Ledger

**A living, compounding meta-analysis of our edge search.** After every test, two questions get logged:
*Questions we should have asked (before running)* and *Things we should have seen*. The point is to
compound judgment across sessions so we stop re-learning the same lessons — a companion to `findings.md`
(which logs *what* was tested) focused on *how our thinking was wrong*.

> Trader's account (the constraint that reframes everything — see Ledger #4):
> **~$10k, cash only, BUY-ONLY options (calls & puts, no writing, no spreads). 1–7 concurrent positions.
> Willing to trade any liquid ticker.** All prior backtests assumed *holding the underlying* — most do
> not transfer directly. Read Ledger #4 before applying any result below.

---

## Session 2026-07-17 — the reframe

The program spent 20+ prior cycles asking *"what price pattern predicts the next move in SPY/QQQ/IWM?"*
and killed everything (see `findings.md`). This session stepped back and asked **where real edges
structurally live**, testing three reframes: (a) wider/less-efficient universe, (b) risk-premium
harvesting over prediction, (c) fit the edge to the trader's real structural advantage.

**Pre-ledger findings this session (recorded for continuity):**
- **Swing win-rate is an illusion.** On SPY, a tight profit target manufactures a **93–96% win rate with
  ~zero/negative expectancy** and a −26% tail. Win rate and edge are near-inversely related — bracket geometry.
- **"3 down days → bounce" is drift.** +0.33%/5d, 64% win, but the *next-day* move is a coin flip (+0.015%),
  only ~+0.19% is attributable to the dip, and it's not separable from just being long. edge-prosecutor
  ran the full gauntlet on 3 dip-family candidates → **clean triple KILL** (block-bootstrap p=0.096/0.212/0.287;
  all lose B&H CAGR; same family as the killed 2026-06-20 dip-in-uptrend cousin).

---

## Ledger #1 — Cross-sectional reversal, liquid large-caps (30 names, 2003–2026)
**Result: KILL.** Market-neutral (long oversold / short overbought quintile) — so *not* drift-in-disguise.
Every horizon lost net of 10bp cost. Real 1-day reversal exists (+3.5%/yr gross) but is **entirely eaten by
cost** (HFT's game). Sign flips to *momentum* at multi-week horizons. Only 2008 (dispersion spike) paid.

- **Questions we should have asked:** Can we even *access* the universe where the edge lives (illiquid names)?
  What is our *true* per-name round-trip cost — the entire gate? Should we test momentum, which the data
  volunteered, instead of reversal?
- **Things we should have seen:** Survivorship bias (hand-picked survivors) *favored* the long leg, and reversal
  *still* lost → a stronger KILL. **Market-neutral construction is a reusable weapon** — it removed the drift that
  fooled every earlier long-only test; apply it to every "edge" from now on. The clean-data names (survivors,
  large-caps) are exactly the *efficient* ones — data quality and edge live in opposite places.

## Ledger #2 — Trend-exit overlay, SPY (200-day SMA, 2003–2026)
**Result: REAL / VALIDATED.** Hold SPY above the 200-day, cash (T-bills) below: **max drawdown −56% → −19%,
Sharpe 0.56 → 0.64.** GFC −56%→−16%, COVID −34%→−19%, 2022 −25%→−14%. Cost: ~2.4%/yr CAGR (6.7 vs 9.1)
and whipsaw in choppy years (153 switches/23y). The one thing that survived scrutiny this session.

- **Questions we should have asked:** How do we *avoid losses*, not just pick entries? (20+ tests on entries,
  zero on risk overlays.) Is "regime" just "which side of the trend line am I on"? (Largely yes — and it pays.)
- **Things we should have seen:** "Can't predict direction" ≠ "can't manage risk" — the lab conflated them.
  Trend-following is the *missing half of the barbell*: mean-reversion tested to death, trend-following never.
  A design-level blind spot, not just a single test.

## Ledger #3 — Tiered survivorship-free reversal, full US market (2018–2026, delisted included)
**Result: KILL — and the thesis came back *backwards*.** Tiered by dollar-volume, market-neutral:

| Tier ($-vol/day) | Gross ann. | Net ann. | Sharpe |
|---|---|---|---|
| micro $0.1–2M | +1.3% | **−39.0%** | −3.14 |
| small $2–8M | +9.5% | −15.7% | −1.23 |
| smid $8–30M | +18.0% | +2.8% | 0.23 |

Reversal is *stronger* as liquidity *rises* (opposite of the thesis); micro-caps just bleed. Net of realistic
cost the illiquid tiers are destroyed (micro −39%/yr, negative *every year*). The only net-positive cell (smid)
is driven entirely by the **short leg** (dumping hot names) — which needs borrow retail can't get.

- **Questions we should have asked:** Is the illiquidity premium *alpha* or *compensation*? (Compensation — it
  exists to pay for the cost/risk of trading illiquid names; harvesting it means paying that cost, netting ~0.
  This is *why* it persists.) Can we even *short* these names? (No — the profitable leg is unexecutable for retail.)
  Long vs short leg, separately, always.
- **Things we should have seen:** I *championed* "trade illiquid names funds can't" last turn — and it **inverted**
  the trader's advantage: the tradeable edge is short-side, which funds (prime borrow) are *better* at. I stated a
  directional prediction and the data refuted its *direction* — hold priors loosely; trust the construction, not the prior.

## Ledger #4 — THE ACCOUNT MISMATCH (largest blind spot of the session)
**Realization, not a test.** Every backtest above assumed **holding the underlying at ~5bp cost.** The trader's
real account is **buy-only options, $10k, cash** — 50–200bp cost, theta decay, expiry, non-linear payoff, and
capped-loss defined risk. **Most results do not transfer:** the trend-following win was measured on shares he
can't cheaply hold; the reversal/cross-sectional tests need shares/shorting/breadth impossible with $10k buy-only;
the premium-harvest edge requires *writing* options — forbidden.

- **Questions we should have asked — in the FIRST message:** *What can this account actually trade?* We optimized
  against a generic institutional account for the whole session before learning the real one.
- **Things we should have seen:** Buying options is a **positive-skew / convexity** instrument — toxic for
  prediction (bleeds theta) and for premium-harvest (wrong side), but a **natural fit for trend-following**
  (positive-skew strategy in a positive-skew instrument). The constraint doesn't kill the search; it *selects*
  the one validated edge that fits: trend/convexity via bought calls (and puts on trend-breaks).

---

## Ledger #7 — Regime-aware trend-following ("restraint inside trends") — SPY 2003–2026
**Result: PROMISING — the first genuine *improvement* to the validated edge.** Conditioning trend-following exposure on trend QUALITY (Kaufman Efficiency Ratio / ADX — chop vs clean trend):

| | Sharpe | maxDD | CAGR | avgExp |
|---|---|---|---|---|
| Trend200 plain | 0.64 | −19% | 6.7% | 75% |
| + ER-scaled | 0.99 | −9% | 5.6% | 33% |
| + ADX-scaled | 1.01 | −10% | 5.0% | 25% |
| + ADX-gate (fewer switches) | 0.79 | −15% | 5.2% | 26% |

Restraint in chop ~doubles Sharpe (0.64→1.0) and halves maxDD (−19%→−9%). This is ChatGPT-audit "regime" validated empirically — in RISK form (cut exposure in chop), not the direction-prediction form the lab killed.
- **Question we should have asked earlier:** exposure is a free variable — why were we always all-in-or-all-out? Trend *quality* (ER/ADX) is a cheap, exogenous restraint dial.
- **Things we should have seen / still to check:** the Sharpe ~1.0 is GROSS of turnover (scaled versions switch 335–1313×) — model transaction cost, prefer GATES over continuous scaling. Single-asset, un-optimized thresholds → needs cost model + walk-forward + universe check before deployable. With margin, the −9% DD curve can be levered ~2× toward B&H return at half its drawdown.

## Ledger #8 — Constituent mining (top-25 SPY/QQQ holdings, 2015–2026)
**Result: more dead ends confirmed + 3 novel leads + 1 free primitive.**
- **Dead (confirmed again):** ETFs are ~1 asset (SPY–QQQ corr 0.93); NO constituent leads the ETF (next-bar ≈ −0.10 for every name = the killed cost-eaten 1-day reversal); "narrow leadership → bearish" narrative refuted (corr ≈ 0); earnings-gap spillover & breadth = killed dip-drift.
- **Structural fact (novel, current):** correlation SPIKES in crises (COVID 0.76 — diversification vanishes when needed) and has COLLAPSED to an 11-yr low in **early-mid 2026 (~0.05–0.07, ~5× below normal)** — the most extreme dispersion / stock-picker's regime in the data, happening NOW.
- **Free primitive:** a **constituent-implied dispersion/correlation index** computable entirely from bars already ingested — a VIX-free vol-regime signal (the data gap the lab kept hitting), leakage-safe, also a candidate V6 feature.
- **3 ranked LEADS (unproven):** (1) dispersion index as a 1-DAY-tail gate for the premium survivor (redundant w/ realized vol at 21d — test only at 0DTE horizon); (2) regime-conditional cross-sectional relative-strength momentum — market-neutral single-name trend pays in HIGH-corr regimes (t=2.18, but overlapping-sample inflated → needs block-bootstrap); (3) **in dispersion regimes, run trend-following on SINGLE NAMES not the index** (index diversifies away the trend; names keep it) — fits the ALIVE thesis + the account, and 2026 IS such a regime.

## Ledger #9 — Prosecution OVERTURNS #7: regime-gating was a backtest artifact
**Result: KILL (edge-prosecutor + honest re-check).** Ledger #7's "promising" regime-gate was manufactured by three flaws I introduced:
1. **Fabricated 4% cash yield** on parked cash (`consolidated.mjs:47`, `regime_test.mjs`). Real T-bills ≈0% for 2009–2021. Honest re-check (SPY 0% cash): ADX-scaled Sharpe **1.01→0.41**, ADX-gate **0.79→0.36** — both now BELOW plain trend (0.55) and buy&hold (0.56).
2. **Cash-parking / lower-beta trap** — the exact trap I documented in Ledger #1 and then walked back into. Prosecutor's synthetic-data control (no real skill) reproduced my whole Sharpe ladder purely from falling exposure; at 0% cash the gates collapse below plain trend. The gate converts equity exposure into a fictional coupon; it is not alpha.
3. **Survivorship** (24 current mega-cap winners; EW buy&hold 20.7% vs SPY 8.8%) + **gross dispersion split** (cost dropped). Decisive survivorship-free re-run couldn't run (transient dead key).
- **Thing I should have seen:** I had ALREADY killed a candidate for cash-parking Sharpe inflation (Ledger #1) and written "re-express to check it isn't drift" as standing principle #2 — then made the *same* error twice more, plus a fabricated risk-free. Adversarial prosecution is not optional even (especially) when a result excites me.
- **Honest session bottom line:** levered to equal risk, plain trend ≈ buy&hold (9.0 vs 9.1% CAGR); gates are worse (5–6%). **No alpha found all session.** Trend-following is a real DRAWDOWN DIAL (−56%→−21% unlevered, at a return cost), not an edge. Everything else: killed.

## Running verdict (what's dead, what's alive)

| Thesis | Status |
|---|---|
| Predict intraday/swing direction | ❌ dead (drift) |
| High win-rate patterns (80–90%) | ❌ illusion (bracket geometry) |
| Cross-sectional reversal (liquid & illiquid) | ❌ dead net of cost / short-leg-dependent |
| "Trade illiquid names funds can't" | ❌ mirage (compensation, not alpha) — and inverts retail's edge |
| Harvest variance/overnight premium | 🔶 real, but requires *selling* — forbidden for a buy-only account |
| **Trend-following / regime exit** | 🟡 **DRAWDOWN DIAL, not alpha** — cuts −56%→−21% unlevered at a return cost; levered to equal risk it just matches buy&hold (Ledger #9). Regime-gating on top = KILLED artifact. |
| Regime-gated trend (single names) | ❌ KILLED — cash-parking + fabricated-cash + survivorship artifact (Ledger #9) |

## Standing principles (distilled)
1. **Judge by expectancy/dollars vs a fair benchmark, never by win rate.** Win rate is engineerable and selects against real edges.
2. **Re-express every long-only "edge" market-neutral** to check it isn't drift.
3. **The null is "just hold" / "just be long," not cash.** An edge must beat the drift.
4. **Respect autocorrelation** (block bootstrap / episode dedup) — IID p-values lie on overlapping trades.
5. **A premium is usually compensation, not alpha.** Ask what risk/cost you're being paid to bear before assuming free money.
6. **Fit the instrument to the payoff:** positive-skew instruments (bought options) for positive-skew strategies (trend), not prediction or premium-harvest.
7. **Ask what the ACCOUNT can trade before designing anything.** (The hardest-won lesson — Ledger #4.)

## Ledger #5 — Options-data access (the pipeline lesson, twice)
**Realization + fix.** Designed a 13-ticker real-options backtest before rate-testing the price endpoint — the exact "verify the options pipeline first" lesson from Ledger #2, ignored. **Polygon option *aggregates* are hard per-minute rate-limited on this key** ("upgrade your subscription"); contract *listings* work, prices throttle → two failed runs (ATM got 0 trades) before the diagnostic caught it. **Fix: ThetaData** — the lab's own options source via the `thetadata` Python lib (auth by `THETADATA_API_KEY`, runs on `py -3` = Python 3.14). One bulk `option_history_greeks_eod` call returns a whole chain with **real bid/ask + greeks + IV**, covers all 13 tickers (ETFs/sectors/single names), no per-contract wall.
- **Question we should have asked:** What's the *rate limit* on the exact endpoint this test hammers? (Not the stock endpoint — the *options* one.)
- **Thing we should have seen:** I wrote "verify the options pipeline before trusting it" into Ledger #2, then built a 700-call backtest without a single rate probe. Verified small before scaled — *actually do it*, don't just log it. The trustworthy SPY-only fallback (throttled, every trade audited) is the model.

## Ledger #6 — Trend-following via BOUGHT options, full 13-ticker, real ThetaData bid/ask (2024–2026)
**Result: the account-fit strategy underperforms — KILL as an edge; usable only as high-risk leverage.** 418 real trades, honest buy-ask/sell-bid fills.
- **Puts on downtrends = catastrophe (2% win, book ×0.01–0.03).** In a bull market every sub-200d dip reversed up → buying puts fought drift + theta + variance premium simultaneously. The symmetric "buy puts on swing-shorts" instinct is dead; the safe short-side move is CASH, not puts.
- **Calls on uptrends = positive book (ITM ×1.96 / ATM ×2.53 / OTM ×2.96)** — but all with **−78% to −92% maxDD**, vs SPY buy&hold ×1.32 at ~−19% DD. Paid 4–5× the drawdown for 1.5–3× the return → **leverage, not alpha; risk-adjusted worse than buy&hold** even in the most bull-favorable 2yr window.
- **OTM confirmed: most return, most ruin.** Highest book (×2.96, +709% best) but median −19%, **21% near-total-loss**, −92% DD. On a non-replenishable $10k account, −92% ≈ wiped *before* the jackpots that carry the average arrive. Jackpot-dependent and path-fragile.
- **Questions we should have asked:** Is a positive book in a 2yr bull just *leverage*? (Compare risk-adjusted to buy&hold, always — it lost.) Does the put side even make sense against a rising drift? (No.)
- **Things we should have seen:** "Beats buy&hold on total return" is meaningless without the drawdown — the −92% DD is the whole story for a small account. Bought options didn't rescue trend-following; they amplified its whipsaw into ruin-risk. The validated edge lives in the UNDERLYING (−19% DD), which this account can only crudely approximate with *low-leverage ITM calls, sized tiny* — not OTM lottery tickets.

**Session conclusion:** across prediction, reversal, illiquidity, and now bought-options, nothing beat simple trend-following *on the underlying* risk-adjusted. For a $10k buy-only-options account the least-bad expression is **ITM calls on strong uptrends, sized small, short-side to cash (never puts)** — accepting it's leverage, not a discovered edge.

## Metric dictionary (REQUIRED — future reports must distinguish these explicitly)
- **Target-hit rate** = fraction of events whose price reached the frozen target (e.g., signal-day 20d-SMA) intraday. NOT a win rate.
- **Positive-terminal-return rate** = fraction of events with net terminal return > 0. This is the "win rate" for expectancy reconciliation.
- These are DIFFERENT partitions (a timeout trade can end positive without touching the target). Expectancy = (nPos/n)·avgPos + (nNeg/n)·avgNeg — reconcile with the *positive-return* partition, never the target-hit rate. (Root cause of the v0.1 reconciliation defect, 2026-07-17.)
- **Path-dependent metrics (MFE/MAE/intraday-DD)** must be reported WITH their distribution + a data-quality pass (see `data-quality-incidents.md`); a single bad tick (DQI-0001) can dominate an average.
- Standing principle #8: never report an average of a path-dependent metric without inspecting its distribution for bad-tick outliers.

## Research register
- **NSE-0004** post-capitulation options-convexity → **REJECTED** at Phase-1 (`killed/2026-07-17_nse0004-options-convexity.md`). Options branch closed.
- **NSE-0005** SPY 200-day regime position-sizing GOVERNOR → **REJECTED** ("mechanical exposure reduction only"; failed equal-risk normalization, CIs span 0, sign-flips across eras, cross-asset inconsistent). SPY lower-band program CLOSED as a primary vehicle (naked MR, failure-state, options-convexity, 200d sizing all failed gates). Reopen only on new causal evidence.
- **NSE-0006** portfolio VOLATILITY-TARGETING (generic overlay, not alpha) → **PARKED: "cost-sensitive risk overlay."** Phase-0 reproduced Policy D exactly. Gross: real (Sharpe 0.56→0.70, beats matched-exposure constant leverage → dynamic de-risking is real). NET of 5.5% financing: benefit evaporates (B−A Sharpe CI spans 0; net-negative across SPY/QQQ/IWM/DIA/TLT/GLD/DBC unless leverage-capped). Procyclical (deleveraged to floor at the 2020-03-23 bottom, missed +22.5% rebound). Not adopted — an overlay needs a validated underlying, and none exists (Northstar-strategy validation BLOCKED). Data: DQ-0001 corrected (2004-08-18 bad high; 7 anomalies 2004-08).

- **NSE-0007** Failed-Auction / Trapped-Participant (daily). Bull-trap SHORT side **REJECTED** (worse than random at every horizon, fights drift; no rescue attempts authorized). Bear-trap LONG side (failed breakdown < prior-day low → reclaim → long) = **unvalidated candidate under adjudication**. v0.1 on 24 current mega-caps: beats random (+0.8–1.2pp @5–10d) but that's drift+survivorship; only marginally beats the ordinary-reclaim control (+0.2–0.3pp prior-day) and FAILS for prior-week levels. Random control was MIXED long/short → invalid for a long-only comparison. Primary estimand for adjudication: failed-breakdown-long − matched ordinary-reclaim, survivorship-free (delisted-inclusive PIT universe), dependence-aware CIs. → **REJECTED 2026-07-17** ("Ordinary-reclaim effect only"; matched incremental +0.002pp @5d, CI [−0.143,+0.144] spans 0; raw FBL @5d 0.583→0.124 survivorship-free; trap adds no ranking value). My v0.1 ordinary-reclaim control was DEGENERATE (`close[i−1]≤low[i−1]` requires close exactly on the low → n=250 vs treated 10,482). → `killed/2026-07-17_nse0007-failed-auction.md`. Reusable: CEM-matched, date-block-bootstrap, delisting-inclusive PIT adjudication harness.

- **NSE-0008** SPY/SPX index IV–RV spread → **REGISTERED as a credible structural risk-premium HYPOTHESIS (not a validated edge).** Scope: index variance-risk-premium harvestability via ONE frozen defined-risk option-selling structure. Dispersion EXCLUDED (separate future card). First slice (22 monthly obs, ThetaData): ATM 30d IV > fwd-21d RV in 17/22 months, mean IV−RV +0.9 vol-pts, median +3.4 — a large negative tail (2025-03 tariff crash: IV 18% vs RV 50%). **Terminology law:** report IV−RV spread, implied-var − realized-var, model-free implied variance, and structure-specific option P&L SEPARATELY — never label a vol-point diff a "variance premium." **Counterparty framing:** who pays / what service (insurance, convexity, mandate, liability-match) / why valuable / what risk must we bear — buyers need not be irrational. Risk-transfer is ONE edge family (alongside information, execution, forced-flow, market-making, operational, behavioral), not doctrine. Phase 0 (data+settlement-engine gate) AUTHORIZED; Phase 1A NOT begun.

## Open threads / next
- Design (non-arbitrary) + pilot: **trend-following expressed via bought ITM calls** across a multi-ticker
  universe, real Polygon option prices (~2yr history = pilot only, no bear-market certification yet).
- Data note: Polygon has grouped-daily (survivorship-free equities, 2003+) and options (~2yr, per-contract). No
  ETF-flow / dealer-positioning feed → the "flow intelligence" the ChatGPT audit wants is not in-hand.
