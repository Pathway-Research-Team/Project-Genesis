# 1-Minute Timeframe — Overtrading Auto-Kill (closing the final report's last gap)

**Date:** 2026-06-17 · **Verdict:** KILL (auto-kill confirmed; the final report's one untested gap, now verified)
**Test-queue item #4.** Script: `ml/experiments/onemin_overtrading_20260617.py`

## Why this test exists
The FINAL NO-TRADE report listed exactly one honest gap: the **1-minute timeframe was never separately run** —
it was *pre-registered as a likely auto-kill on overtrading* but not actually tested. This converts that
assumption into a verified result. Pre-registered criterion: **"1m must survive realistic spread+slippage+
overtrading or auto-kill."**

## Setup
- **Markets:** SPY, QQQ, IWM · **Timeframe:** 1-minute RTH bars, real Polygon data 2019-06 → 2026-06 (~686k 1m bars/ticker)
- **Test A — overtrading stress (frequent mean-reversion):** every 1m bar with RSI(14,1m) < {25,30,35} → enter next-bar open, exit after {5,15,30} minutes, no overlapping positions. Take EVERY signal. Cost 2/5/10 bp.
- **Test B — direction check:** first-of-day 1m ORB (30-min opening range), hold to EOD, net 5 bp.

## Results
### A) Frequent 1m mean-reversion (pooled SPY/QQQ/IWM)
| signal | trades | trades/day | gross/t | net@2bp | net@5bp | net@10bp | win@5bp |
|--------|--------|-----------|---------|---------|---------|----------|---------|
| RSI<25, +5m | 14,860 | 8.6 | +0.001% | −0.019% | −0.049% | −0.099% | 35% |
| RSI<30, +5m | 29,965 | 17.0 | +0.001% | −0.019% | −0.049% | −0.099% | 33% |
| RSI<30, +30m | 17,089 | 9.7 | −0.007% | −0.027% | −0.057% | −0.107% | 42% |
| RSI<35, +5m | 56,048 | 31.7 | +0.000% | −0.020% | −0.050% | −0.100% | 31% |
| (all 9 cells) | 9.9k–56k | 5.7–31.7 | +0.001%…−0.012% | all <0 | all <0 | all <0 | 31–42% |

- **Gross expectancy is ≈ 0** (+0.001% to −0.012%/trade) — there is **no micro mean-reversion edge** at 1m; "oversold" on 1m fires up to 17–32×/day and predicts nothing.
- **Net is negative at every threshold/hold/cost** — and the **overtrading amplifies it**: at ~17 trades/day × 5 bp ≈ 85 bp/day of pure cost drag.

### B) First-of-day 1m ORB (30-min OR, hold to EOD, net 5 bp)
| cell | n | %long | win | exp/t | drift | ci_lo | nullP |
|------|---|-------|-----|-------|-------|-------|-------|
| SPY | 1,753 | 54% | 48% | −0.049% | −0.003% | −0.087% | 0.999 |
| QQQ | 1,741 | 54% | 50% | −0.042% | −0.003% | −0.091% | 0.990 |
| IWM | 1,732 | 50% | 50% | −0.054% | −0.000% | −0.105% | 0.998 |
| POOLED | 5,226 | 52% | 49% | −0.049% | −0.002% | −0.088% | 1.000 |

Identical to the 5m ORB result: ~50% win, negative net, null p≈1.0. **Direction is not hiding at finer resolution.**

## Validation battery
- **Gate 1 — expectancy after cost:** FAILS — negative in all 9 mean-reversion cells and all 4 ORB cells. (Auto-kill.)
- **Overtrading:** the defining 1m problem — 5.7 to 31.7 trades/day; gross≈0 means cost is the entire P&L.
- **Random-entry null (ORB):** p≈0.99–1.00 — no directional information.
- **Per-ticker:** all negative incl. SPY alone. Cost stress 2/5/10 bp: negative throughout.

## Why it failed
At 1-minute resolution there is **no exploitable edge in either direction or mean-reversion** — gross is
statistical zero — and the high signal frequency turns the spread into a dominant, unavoidable cost. This is
the cleanest overtrading auto-kill: you cannot trade your way to an edge that isn't there, and trading more
only pays more spread. Finer resolution does not reveal a hidden edge; it amplifies the cost problem.

## Lesson learned
**1m on index ETFs is the worst case of the program's unifying truth:** intraday gross ≈ 0, cost decisive, and
frequency makes 1m strictly worse than coarser timeframes. The pre-registered auto-kill is **confirmed, not
assumed.** With 1m verified, all five required timeframes (1m/5m/15m/1h/4h) are now formally covered — the
intraday discovery space is exhaustively closed. **Final verdict: KILL.**
