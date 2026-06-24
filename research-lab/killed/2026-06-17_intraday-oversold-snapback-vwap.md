# KILLED — Intraday Oversold Mean-Reversion Snapback to VWAP (5m & 15m)

**Date:** 2026-06-17 · **Verdict:** KILL (gate 1 — expectancy ≤ 0 net of cost, all cells)
**Strategic-note priority #1** (the one family that can *legitimately* show 75–85% win). Script: `ml/experiments/oversold_snapback_20260617.py`

## 1–2. Name & plain-English thesis
**Intraday oversold snapback.** When a liquid index ETF gets stretched *below* its session VWAP (the day's volume-weighted fair value), it tends to "snap back" up toward VWAP. Buy the stretch, sell the reversion. This is the **one setup that can honestly produce a high win rate** — a small mean-reversion target gets hit often — so it gets the mission's own anti-illusion scrutiny: we report the bracket's win rate **and** the honest dollars **and** the loss tail.

## 3–4. Timeframe / tickers
5-minute and 15-minute RTH bars; SPY, QQQ, IWM; real Polygon 1m data 2019-06 → 2026-06.

## 5–9. Entry / exit / stop / target / time-exit
- **Stretch metric:** `dev = (VWAP[i] − Close[i]) / ATR[i]`, ATR(14) frozen at signal (no look-ahead).
- **Entry (long):** first bar with `dev ≥ D` and `Close < VWAP`, before 15:30 ET → **next-bar open**. One trade/day.
- **Target:** `Entry + D·ATR` (snap up to ≈VWAP). **Stop:** `Entry − S·ATR` (S=2.0). Resolved bar-by-bar on the entry timeframe, **conservative stop-first** if both touched in a bar, gap fills at the open. **Time-exit:** EOD close.
- Also ran the **hold-to-EOD** (no bracket) version on the identical entries as the honest baseline.
- **Cost:** 5bp round-trip.
- **Neighborhood:** D ∈ {1.0, 1.5, 2.0}.

## 10–16. Results — net of 5bp (all cells KILL)

| Cell | n | Win | avgW | avgL | PF | exp/t | drift | paired-EOD | nullP | maxDD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **snap-D1.0-5m [BRACKET]** | 4277 | **65%** | +0.15% | −0.43% | 0.67 | **−0.050%** | −0.044% | −0.046% | 0.694 | −88% | exp ≤ 0 |
| snap-D1.0-5m [EOD] | 4277 | 48% | +0.65% | −0.69% | 0.87 | −0.046% | −0.044% | −0.046% | 0.577 | −90% | exp ≤ 0 |
| snap-D1.5-5m [BRACKET] | 3744 | 55% | +0.25% | −0.42% | 0.71 | −0.054% | −0.044% | −0.064% | 0.816 | −88% | exp ≤ 0 |
| snap-D2.0-5m [BRACKET] | 3178 | 48% | +0.33% | −0.41% | 0.74 | −0.056% | −0.044% | −0.072% | 0.845 | −84% | exp ≤ 0 |
| snap-D1.0-15m [BRACKET] | 3024 | 60% | +0.27% | −0.56% | 0.73 | −0.060% | −0.045% | −0.073% | 0.879 | −85% | exp ≤ 0 |
| snap-D1.5-15m [BRACKET] | 2198 | 52% | +0.40% | −0.51% | 0.83 | −0.041% | −0.045% | −0.059% | 0.379 | −61% | exp ≤ 0 |
| snap-D2.0-15m [BRACKET] | 1438 | 47% | +0.46% | −0.48% | 0.84 | −0.041% | −0.045% | −0.041% | 0.441 | −49% | exp ≤ 0 |

- **The illusion, captured live:** D1.0-5m wins **65%** of trades yet **loses −0.050%/trade** — avgW +0.15% vs avgL −0.43%, PF 0.67. Tiny clipped wins, rare large losses (worst-5 single trades: −2.55%, −2.28%, −1.89%, −1.84%, −1.59%).
- **Max drawdown:** −49% to −90% — a steadily bleeding equity curve, not a survivable one.
- **Avg hold:** entry to target/stop/EOD (minutes to a few hours).

## 17–19. Time-of-day / 22. Buy-and-hold
Entry window 09:45–15:30; no slice positive. **Beats B&H?** No — exp ≤ drift in every cell.

## 23. Random-entry null
nullP 0.38–0.99 (D1.0-5m bracket 0.69) → indistinguishable from random long entries. The snapback timing carries **no** dollar edge after cost.

## 24. Year-by-year
Negative in essentially every year 2019–2026 for every cell (a couple of +0.02–0.05% blips in 2020/2025, swamped by −0.04 to −0.12% elsewhere). No year carries it; no year saves it.

## 25. Per-ticker
All negative including SPY-alone (`ticker_ok = False` everywhere).

## 26. Parameter stability — **the decisive illusion test**
Paired test, **bracket exp − hold-to-EOD exp from the *same* entries**: CI **straddles zero in every cell** (D1.0-5m: −0.004% [−0.049, +0.038]; best D1.5-15m: +0.019% [−0.019, +0.054]). → **the small target adds nothing**; it only converts a 48% / big-win distribution into a 65% / tiny-win distribution with the *same* (negative) dollars. Shrinking the target further would push win rate toward 75–85% but **cannot create dollars** — that is the rejected illusion by construction.

## 27–28. Final verdict / grade
**KILL — all 7 cells**, gate 1 (negative net-cost expectancy). **Grade: Kill.** 0 survivors.

---

## Lesson learned
This is the mission's rejection rule *"it only looks good because of a small target and large stop"* demonstrated empirically — except it doesn't even look good: **65% win, negative expectancy.** The oversold *entry timing* (real in the hourly RSI study, beats random p≈0.0005) does **not** translate into a tradeable intraday dollar edge at 5m/15m: the snapback move is smaller than the spread + the rare large adverse continuations. Confirms and extends [[intraday-oversold-bracket-illusion]] to the VWAP-snapback formulation. **Win rate is not edge; the bracket-vs-paired-EOD diff CI is the honest test, and it is ~0.**
