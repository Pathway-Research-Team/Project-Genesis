# Overnight Effect — Intraday-vs-Overnight Return Decomposition (SPY/QQQ/IWM)

**Date:** 2026-06-17  **Verdict:** WATCHLIST (real positive-expectancy effect, but cost-fragile, ~55% win not 75–85%, and not intraday)
**Test-queue item #5.** Script: `ml/experiments/overnight_decomp_20260617.py`

## Plain-English thesis
Every prior test in this lab exited at the 4pm close and found a coin flip. This one asks the opposite
question: what if you hold **overnight**? Split each day's move into two legs — the **overnight** leg
(buy at the 4pm close, sell at the next 9:30 open) and the **intraday** leg (buy at the open, sell at the
close). For index ETFs the well-documented "overnight effect" says almost all of the long-run return is
earned overnight while you're *not* watching, and the intraday session is roughly flat.

## Setup
- **Markets:** SPY, QQQ, IWM   **Timeframe:** daily (overnight = close→open hold)   **Window:** 2010 → 2026-06 (official daily auction OHLC, ~12,104 ticker-days pooled)
- **Strategies:** ON_all (hold every night), ID_all (hold every day intraday), ON_up (overnight only when prior close > SMA50), ON_dn (overnight only after a down day).
- **Exit:** next open (overnight) / same close (intraday). **Stop/Target:** none — raw leg returns.
- **Cost:** trading daily ≈ 250 round-trips/yr, so cost is decisive. Reported at **1 / 2 / 5 bp** round-trip. (Lab standard is 5 bp; for once-a-day auction fills on the most liquid ETFs on earth, 1–2 bp is the more honest assumption.)

## Results (pooled, gross, 2010–present)
| Leg | mean/day | win | annualized |
|-----|----------|-----|-----------|
| **overnight** | **+0.0404%** | **55.2%** | **+10.7%/yr** |
| intraday | +0.0170% | 53.5% | +4.4%/yr |
| full (B&H) | +0.0575% | 54.7% | +15.6%/yr |

**→ ~2/3 of the equity premium accrues overnight; the intraday session is the small leftover. This is the structural reason all 5 prior intraday price-action tests were coin flips.**

### Net of cost (the decisive table)
| cost | ON_all ann | ON_all ci_lo/day | ID_all ann | ON_dn ann (best selective) | maxDD ON_all | maxDD B&H |
|------|-----------|------------------|-----------|---------------------------|--------------|-----------|
| 1 bp | **+8.0%** | +0.0053% (>0) | +1.8% | +11.9% | −29.6% | −42.3% |
| 2 bp | **+5.3%** | −0.0033% (≈0) | −0.8% | +9.1% | −31.4% | −42.3% |
| 5 bp | **−2.4%** | −0.0355% (<0) | −8.0% | +1.1% (ci≈0) | −86.8% | −42.3% |

- **Win rate:** 51–57% across cost levels — nowhere near the 75–85% mission.
- **avgW≈avgL** (≈0.48% vs −0.52% overnight) — symmetric; the edge is the 55% frequency, not payoff skew.
- **Gap-risk tail:** 1%-worst overnight = −2.2% to −2.5% (vs intraday −2.9%); rare adverse gaps exist but overnight's tail is *smaller* than intraday's.

## Validation battery
- **Gate 1 — expectancy after cost:** PASSES at 1–2 bp (ON_all +5–8%/yr, ci_lo ≥ ~0); **FAILS at the lab's strict 5 bp** (ON_all −2.4%/yr). **Cost-fragile** — this is the binding caveat.
- **Gate 2 — beats buy-and-hold:** NO on total return — full B&H (+15.6%/yr) beats overnight-only because B&H captures *both* legs. Overnight's advantage is **risk-adjusted**: ~half the drawdown (−20% to −31% vs −42%) for ~2/3 the return. The "same-window B&H" for an always-overnight hold is degenerate (it *is* the overnight buy-and-hold).
- **Gate 3 — random-night null (selectivity):** the selective filters do NOT significantly beat random nights — ON_dn p=0.089, ON_up p=0.390. **The overnight effect is a broad always-in beta-timing phenomenon, not a selectable alpha signal.**
- **Gate 4 — year-by-year:** ON_all positive in 13/17 years @2 bp; only 2022 materially negative (−0.082%/day). Broad, not one-year-dependent. ID_all is far choppier (negative in many years).
- **Gate 5 — per-ticker:** consistent across SPY/QQQ/IWM at 1–2 bp; at 5 bp SPY goes slightly negative while QQQ/IWM stay positive.
- **Gate 6 — neighborhood:** ON_up trend filter is robust across SMA 20–200 (+0.020% to +0.025%/night, win 53–55%) — not knife-edge.
- **Gate 7 — simple & tradeable:** trivially simple (MOC buy / MOO sell). Practical issue = the daily cost drag and overnight gap risk.

## Why WATCHLIST (not SURVIVOR, not KILL)
It is the **first real, robust, positive-expectancy effect** the lab has found, and it explains every prior
kill. But it misses the mission on three counts: (1) ~55% win, not 75–85%; (2) it is an **overnight** hold,
the opposite of the intraday mandate; (3) it is **cost-fragile** — positive at a realistic 1–2 bp, negative
at the lab's strict 5 bp — and the selectivity adds no significant alpha (pure beta-timing). It does not beat
full buy-and-hold on total return, only on drawdown.

## Lesson learned & next test
**The drift lives overnight; the intraday session is a coin flip. Stop hunting for intraday *directional*
edge on index ETFs — it structurally isn't there.** Worth keeping because: (a) it is the correct null model
for everything else (any intraday strategy must beat "just hold overnight"); (b) the risk-adjusted profile
(half the drawdown) is genuinely attractive if cost can be held to 1–2 bp via auction fills.
**Next:** model realistic MOC/MOO auction slippage precisely; test whether a vol-regime overlay (skip
overnight when VIX-proxy is extreme — 2022 was the only bad year) lifts the risk-adjusted return enough to
matter. **Final verdict: WATCHLIST.**
