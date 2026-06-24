# 5-Minute Opening Range Breakout (ORB) & Opening Range Failure (ORF)

**Date:** 2026-06-17  **Verdict:** KILL (gate 1 — expectancy ≤ 0 net of cost)
**Test-queue item #1.** Script: `ml/experiments/orb_5m_20260617.py`

## Plain-English thesis
The first 15–30 minutes of the day set a high/low "opening range." The classic intraday idea: when
price breaks **above** that range it keeps going up (go long); when it breaks **below**, it keeps going
down (go short) — *breakout*. The mirror idea — when a breakout immediately fails and snaps back into
the range, fade it — is the *opening-range failure*. Tested both, dollar-first, exit at the 4pm close.

## Setup
- **Markets:** SPY, QQQ, IWM
- **Timeframe:** 5-minute RTH bars (09:30–16:00 ET), real Polygon minute bars resampled, 2019-06 → 2026-06 (~137k 5m bars/ticker)
- **Entry (breakout):** first post-OR 5m **close** beyond the opening-range high/low → enter at the **next bar open**, direction = break direction. One trade/day max.
- **Entry (failure):** after a break, first bar within 6 that **closes back inside** the OR → fade at next open.
- **Exit:** same-day RTH close (15:55 bar close == EOD). No overnight hold.
- **Stop / Target:** none — measured as honest **hold-to-EOD dollars** (a bracket would only reintroduce the documented "bracket geometry" illusion; this judges the raw directional edge).
- **Time-exit:** EOD; signal must occur by 15:30 to allow ≥30 min to work.
- **Opening-range lengths tested:** 15 min and 30 min.
- **Cost:** 5 bp round-trip (live-realistic for these ETFs: ~1bp spread/side + slippage). Stress also run at 10 bp.

## Results (pooled SPY+QQQ+IWM, net 5 bp)
| Cell | n | %long | win | avgW | avgL | PF | exp/t | drift | ci_lo(95%) | nullP | verdict |
|------|---|-------|-----|------|------|----|-------|-------|------------|-------|---------|
| ORB breakout 15m | 5265 | 51% | 50% | +0.64% | −0.74% | 0.88 | **−0.043%** | −0.001% | −0.081% | 1.000 | KILL |
| ORB breakout 30m | 5184 | 53% | 49% | +0.59% | −0.69% | 0.84 | **−0.056%** | −0.002% | −0.093% | 1.000 | KILL |
| ORF failure 15m  | 3061 | 52% | 45% | +0.72% | −0.65% | 0.91 | **−0.034%** | −0.002% | −0.080% | 0.996 | KILL |
| ORF failure 30m  | 3049 | 50% | 43% | +0.70% | −0.60% | 0.88 | **−0.042%** | +0.000% | −0.088% | 1.000 | KILL |

- **Number of trades:** 3,049–5,265 (well powered).
- **Win rate:** 43–50% — nowhere near the 75–85% mission, and combined with negative expectancy.
- **Profit factor:** 0.84–0.91 (< 1 = losing).
- **Max drawdown:** monotonic equity bleed (PF<1); not separately reported because the cell is dead at gate 1.
- **Expectancy per trade:** **negative in every cell** net of 5 bp.

## Validation battery
- **Net-of-cost expectancy:** FAILS — negative for all 4 cells. (Gate 1 → KILL, stop here per protocol.)
- **Buy-and-hold / same-window drift:** signal exp ≈ drift and the 95% day-block bootstrap CI is **entirely below 0** (ci_lo −0.08% to −0.09%). No edge over just being in the market.
- **Random-entry null:** p ≈ 0.996–1.000 — random same-direction entries on the same window do **as well or better**. Zero directional information.
- **Per-ticker:** SPY −0.034%, QQQ −0.027% to −0.051%, IWM −0.010% to −0.070% — **all negative**, including SPY alone.
- **Year-by-year:** negative in essentially every year (only isolated +0.01%/+0.04%/+0.10% blips, mostly 2020/2022); edge dies without the best year. No year carries it because there is no edge to carry.
- **Parameter neighborhood (extra robustness, even though already killed):**
  - "Strong-breakout" buffer (break must clear the OR edge by 0.1–1.0× the OR range): exp/t stayed −0.037% to −0.056%, win ~46–50%, PF 0.83–0.88. No buffer flips it positive.
  - Volume-confirmed breakout (entry-bar volume > day's post-OR median): −0.059%/t, win 49%, PF 0.83.
- **10 bp cost stress:** moot — already negative at 5 bp.

## Why it failed
The breakout direction split ~50/50 long/short, win rate ~50%, and avgW ≈ avgL: the setup is a **symmetric coin flip** with no directional information (null p≈1.0). Hold-to-EOD dollars are therefore ~0 gross and **negative after cost**. No opening-range length, no strength buffer, no volume filter, and no single year rescues it. This is the EOD-exit "raw edge" measurement; attaching a tight target/stop would only manufacture a high win rate out of bracket geometry — the exact illusion this lab exists to reject.

## Lesson learned
On liquid index ETFs, the naked 5-minute opening-range break carries **no exploitable directional edge** — it is noise that bleeds the spread. High intraday trade frequency (3k–5k trades) makes the cost drag decisive. Consistent with prior kills: deterministic intraday price-action rules on SPY/QQQ/IWM do not produce a tradeable dollar edge; judge by dollars vs. same-window drift, never by a bracketed win rate.

**Final verdict: KILL.**
