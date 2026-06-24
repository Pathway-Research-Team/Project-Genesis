# KILLED — Late-Day / Power-Hour Continuation (INTRADAY, exit at close)

**Date:** 2026-06-17 · **Verdict:** KILL (gate 1 — expectancy ≤ 0 net cost, all intraday cells)
**Archetype #14.** Script: `ml/experiments/lateday_continuation_20260617.py`
*(The overnight-hold variant of the same signal is a separate, positive result → `watchlist/2026-06-17_intraday-momentum-overnight-carry.md`. This file covers only the INTRADAY, exit-at-close strategy, which is what the mission asks for.)*

## 1–2. Name & plain-English thesis
**Late-day continuation.** Folk wisdom: by the afternoon the day's direction is set, and "the trend is your friend into the close" — if SPY is up by 2–3pm, it should keep rising into the 4pm bell; if down, keep falling. Trade the established direction for the last hour.

## 3–4. Timeframe / tickers
5-minute RTH bars; SPY/QQQ/IWM; real Polygon data 2019-06 → 2026-06.

## 5–9. Entry / exit / stop / target / time-exit
- **Signal:** at decision time T, direction = sign(Close[T] − Open[09:30]) (continuation).
- **Entry:** next 5m bar open after T. **Decision times tested:** 14:00, 14:30, 15:00, 15:30 ET.
- **Exit / time-exit:** same-day RTH close (16:00). No bracket. **Variants:** long+short (LS) and long-only (L).
- **Cost:** 5bp round-trip; stressed to 10bp.

## 10–16. Results — net of 5bp (every intraday/close-exit cell KILL)

| Cell | n | Win | avgW | avgL | PF | exp/t | drift | nullP | maxDD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| LD-14:00-LS-CLOSE | 5247 | 46% | +0.37% | −0.38% | 0.83 | −0.035% | −0.002% | **1.000** | −86% | exp ≤ 0 |
| LD-14:30-LS-CLOSE | 5247 | 44% | +0.32% | −0.34% | 0.73 | −0.051% | −0.003% | **1.000** | −94% | exp ≤ 0 |
| LD-15:00-LS-CLOSE | 5248 | 43% | +0.27% | −0.28% | 0.75 | −0.040% | −0.003% | **1.000** | −89% | exp ≤ 0 |
| LD-15:30-LS-CLOSE | 5246 | 40% | +0.20% | −0.22% | 0.61 | −0.052% | −0.003% | **1.000** | −94% | exp ≤ 0 |
| LD-14:00-L-CLOSE | 2745 | 47% | +0.33% | −0.35% | 0.84 | −0.030% | −0.044% | 0.095 | −60% | exp ≤ 0 |
| LD-15:00-L-CLOSE | 2760 | 42% | +0.25% | −0.26% | 0.69 | −0.048% | −0.057% | 0.147 | −74% | exp ≤ 0 |
| LD-15:30-L-CLOSE | 2790 | 40% | +0.17% | −0.20% | 0.56 | −0.053% | −0.052% | 0.575 | −78% | exp ≤ 0 |

- **Win rate:** 40–47% — below a coin flip, and nowhere near 75–85%.
- The later the decision time, the *worse* it gets (15:30 PF 0.56) — momentum into the close decays, not persists.

## 17–19. Time-of-day
Every decision time 14:00–15:30 is negative; no afternoon window rescues it.

## 22. Buy-and-hold / drift
Fails — exp ≤ same-window drift everywhere (the long-short drift at these windows is ≈0).

## 23. Random-entry null — the informative part
**nullP = 1.000 for every long+short cell** → late-day continuation into the close is *significantly worse* than random afternoon entries. The afternoon session mildly **mean-reverts** into the close; betting continuation is the wrong sign.

## 24–26. Year / ticker / parameter stability
Negative across decision-time neighborhood (14:00→15:30 monotonically worse), both LS and L variants, all tickers. Nothing to stabilize.

## 27–28. Final verdict / grade
**KILL — all intraday (close-exit) cells**, gate 1. **Grade: Kill.**

---

## Lesson learned
The 5th consecutive intraday directional archetype to die, and the cleanest statement of the meta-pattern yet: late-session continuation **held to the close** is not just absent, it's mildly *anti*-predictive (nullP=1.0, the afternoon fades into the close). The *same* signal becomes positive **only when held overnight** — i.e. the afternoon's predictive content is about the **overnight** move, not the rest of the session. The drift lives overnight (see [[overnight-effect-drift-lives-overnight]]); the intraday session is the coin-flip leftover. Intraday-exit late-day momentum on index ETFs is dead.
