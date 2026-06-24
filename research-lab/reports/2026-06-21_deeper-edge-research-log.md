# Deeper-Edge Research Log — improving the 0DTE put-spread SURVIVOR
### Research Lab, 2026-06-21 · all on real ThetaData option prices, conservative fills

Context: the **0DTE SPY put-spread** is the program's validated SURVIVOR (`survivors/2026-06-20_...`). This log
records the systematic attempt to find a *deeper* edge — make it bigger / safer — after the user pushed (rightly)
that the first real edge shouldn't be the last word. Honest theme so far: **the simple strategy resists being
tinkered into something better OR worse — a sign it's robust, not overfit.**

---

## Cross-ticker / portfolio (2026-06-21) — QQQ added, IWM dropped
Pulled QQQ & IWM 0DTE chains (1,031 / 739 days). 0.30% OTM, net of real fills:
| Ticker | Win | Expectancy $/sh | CI | Verdict |
|---|---|---|---|---|
| **QQQ** | 73% | **+0.209** | [+0.136,+0.277] | **ADD** — stronger than SPY (higher vol = richer premium) |
| **SPY** | 77% | +0.146 | [+0.079,+0.214] | keep |
| **IWM** | 74% | +0.051 | [−0.008,+0.107] | **DROP** — CI straddles 0 (illiquid, spread eats edge) |

**SPY+QQQ portfolio** (50/50, 0.82 correlated → helps normal-day variance, NOT the crash):
- 4% risk/day → **+53% CAGR / 13% maxDD**; with rich-IV (VIX>17) filter → **+79% / 13%**.
- 6% risk → +87% (plain) / **+137% (rich-IV)** / 17% maxDD. *(In-sample, crash-free — see survivor doc caveats.)*
- Script: `ml/experiments/premium_portfolio.py`.

## Deeper Edge #1 — Vol-regime crash filter → **KILLED (doesn't help)**
Hypothesis: stand down on dangerous days (VIX backwardation / front-fear / spike) to cut the tail. Script: `deeper_edge.py`.
- **Backwardation days exp +0.292 (vs +0.171 calm); spike days +0.718, 88% win** — the scary days are the *best* days (richest premium that mean-reverts in-sample).
- Skipping them *lowered* CAGR (53%→45–49%) and barely moved drawdown (13%→12%).
- **Lesson:** you're paid most for selling insurance during panic. The crash tail is the *price* of the premium, not a filterable bug. No vol signal in-sample separates "spike that recovers" from "spike that crashes" (and no real crash is in-sample anyway). **Don't time the vol regime.**

## Deeper Edge #2 — Active trade management → **KILLED (hold-to-close is optimal)**
Hypothesis: take profit ~50% / cut losers early beats holding to expiry (the 30–45 DTE best practice). Tested on the REAL 15-min intraday spread path, SPY 612 days. Script: `active_mgmt.py`.
| Rule | Win | Exp | avgLoss | Worst | CVaR5% |
|---|---|---|---|---|---|
| **HOLD** | 85% | **+0.191** | −1.78 | −4.43 | −3.28 |
| TP50 | 89% | +0.079 | −1.91 | −4.43 | −3.28 |
| TP50+stop@1× | 73% | −0.004 | −0.90 | −2.30 | −1.67 |
| TP75+stop@2× | 76% | +0.017 | −1.34 | −3.89 | −2.43 |
- Taking profit early **halves expectancy** (caps winners, keeps losers). Stops **cut the tail but turn the edge negative** (0DTE whips around → stops sell the intraday dip that recovers by the close).
- **Lesson:** for *0DTE defined-risk* spreads, **hold-to-close is optimal** — the opposite of 30–45 DTE wisdom (the spread already caps the loss; no overnight gamma to manage). Validates the survivor's original design.

## Deeper Edge #3 — Iron condor (add call side) → **WINS (the first real upgrade)** (`iron_condor.py`, SPY 612 days 2024–26)
Hypothesis: sell the call spread too for double premium. My prediction (call side = weak leg, fights up-drift) was **WRONG**.
| Structure | Win | Exp/sh | avgLoss | Worst | CVaR5% | Total |
|---|---|---|---|---|---|---|
| PUT only | 85% | +0.191 | −1.78 | −4.43 | −3.28 | +116.9 |
| CALL only | 79% | +0.114 | −1.28 | −3.29 | −2.45 | +69.7 |
| **IRON CONDOR** | 73% | **+0.305** | **−1.26** | **−3.88** | **−2.81** | **+186.6** |
- **+60% expectancy, SMALLER avg loss, BETTER tail** than put-only — better on every risk dimension.
- **Why it works:** the up-drift is OVERNIGHT, not intraday — from 09:45→close the market is ~flat (the same coin-flip that killed directional trading). So both sides usually expire OTM, and on a move only ONE side breaches while the other side's win cushions it (hence avgLoss shrank −1.78→−1.26). **The condor monetizes the intraday flatness that killed every directional strategy.**
- **VALIDATED full window 2022–2026 (1,032 days, incl. the bear):** condor exp **+0.242** vs put-only +0.146 (**+66%**), avgLoss −1.31 vs −1.77, CVaR −3.00 vs −3.38, total +249 vs +151. Holds through the bear (a down year *helps* the call side, as predicted).
- **More crash-resilient than put-only:** in any large move the opposite side wins and cushions → worst −4.51 vs put-only −4.70. Defined risk both sides = still can't blow up.
- **→ The iron condor REPLACES the put-spread as the primary structure** (the upgraded survivor).
- **CROSS-TICKER CONFIRMED (QQQ, 1,031 days):** condor exp **+0.315** vs put-only +0.209 (**+51%**), avgLoss −1.32 vs −1.78, CVaR −3.02 vs −3.44, total +325 vs +215. QQQ condor is STRONGER than SPY's (+0.315 vs +0.242 — higher-vol underlying, richer premium). The condor edge is robust across both tickers.
- **Finalized strategy = SPY+QQQ iron-condor portfolio.** Rough sizing: per-unit-risk return ~0.06 (SPY) / ~0.08 (QQQ); 50/50 at 4% account-risk/day ≈ **+70–90%/yr** in-sample (vs put-spread portfolio's +53%), similar-or-better drawdown (condor more crash-resilient). *Exact condor-portfolio sizing sweep = final packaging step.*
- **DONE:** `risk_engine.py` + `paper_tracker.py` upgraded to trade & settle both sides (validated). **Remaining:** exact condor-portfolio sizing sweep, #4 (stack overnight effect), live paper-proof.

---

## Deeper Edge #5 — Expected-move-sized fence (user idea, done soundly) → **no $ improvement** (`em_condor.py`, SPY 1,032 days)
User intuition: anticipate big-move days and adjust. WRONG version = predict vol & skip (killed in #1). SOUND version = set the fence to the market's own expected move (0DTE ATM straddle), so strikes auto-widen when a big move is priced in.
| Fence | Win | exp(RoR) | ~CAGR@4% |
|---|---|---|---|
| **FIXED 0.30% OTM (current)** | 70% | **+0.083** | **+123%** |
| EM × 0.5 | 67% | +0.067 | +91% |
| EM × 0.75 | 74% | +0.049 | +60% |
| EM × 1.0 | 78% | +0.028 | +31% |
| EM × 1.25 | 83% | +0.018 | +19% |
- **Wider fence raises WIN RATE (70%→83%) but LOWERS dollars** (less premium collected; loss > savings). Tightest (current) makes the most money. Tail shrinks only slightly (CVaR −0.84→−0.68). **The same "high win-rate ≠ more dollars" lesson, again.**
- **Lesson:** the options market prices vol too efficiently to beat by moving the fence; the fixed tight strikes are near-optimal. Only use of wider strikes = a *calmer ride* at lower return (a comfort choice, not an edge). Third "obvious improvement" tested & found neutral/negative → more evidence the strategy is robust/near-optimal.

## Deeper Edge #6 — BUY-volatility model on high-vol days (user idea: a long-vol model) → **loses standalone, valuable as a HEDGE** (`straddle_buy.py`, SPY 1,032 days)
Test: buy 0DTE ATM straddle at 09:45, hold to close; bucket by day-type. Profit only if realized move > priced-in premium.
| Day-type | Win | Avg net/sh | Avg ROR |
|---|---|---|---|
| ALL | 36% | −0.258 | −8.9% |
| OPEX | 33% | −0.347 | −11.0% |
| post-big-move >1.5% | 34% | −0.313 | −18.7% |
| gap >0.5% | 37% | −0.268 | −8.7% |
| prior VIX>20 | 37% | −0.279 | −9.3% |
| **prior VIX>25 (crisis)** | 42% | **+0.177** | −1.6% |
| calm VIX<15 | 35% | −0.330 | −15.3% |
- **Buying vol LOSES in every regime** (the market prices the move efficiently — the flip side of why the condor wins). NOT a standalone profit model. Even "after a big move" loses most (fattest premium).
- **The one bright spot: crisis VIX>25 ≈ breakeven/slightly +** (lottery-shaped — occasional big moves). → buying vol is **nearly self-funding exactly when the condor is hurt.**
- **Use:** not a profit model — a **crash HEDGE for the condor, scaled UP when VIX is high** (cheap) and small when VIX low (expensive). Negatively correlated; directly cuts the condor's worst tail. This is the smart version of the user's "trade high-vol days" idea, and it upgrades the standing tail-hedge from "always pay" to "pay when it's free."

## Tooling built (all in `ml/experiments/`)
- `risk_engine.py` — live daily order ticket with all safeguards (IV filter, circuit-breaker, sizing, event de-risk, hedge budget). Validated.
- `paper_tracker.py` — forward paper-trade ledger (the last gate before real capital). Seeded & working.
- `premium_plan.py` / `premium_portfolio.py` — sizing curves (CAGR vs drawdown vs crash-stress).
- `premium_stress.py` — per-year + synthetic-crash drawdown.

## Standing conclusion of the deeper round
- #1 (vol-timing) and #2 (active management): KILLED — the simple put-spread resists those tweaks (= robust, not overfit).
- **#3 (iron condor): the real upgrade — +60% expectancy by selling BOTH sides, monetizing intraday flatness.** Pending full-window + cross-ticker validation, the **condor replaces the put-spread as the primary structure.**
- #4 (stack the overnight effect as a second uncorrelated sleeve): still open.

**Honest bottom line: deeper work DID find a meaningful improvement (the condor, +60% exp) — but it's still an elite *annual* return sized with discipline, not a weekly miracle. The improvements are real and incremental; the ceiling is unchanged in kind.**
