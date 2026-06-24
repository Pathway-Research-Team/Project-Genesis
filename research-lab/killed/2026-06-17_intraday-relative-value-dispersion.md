# KILLED — Intraday cross-sectional relative-value / dispersion mean-reversion (SPY/QQQ/IWM) — 2026-06-17

**The 16th intraday kill.** First *cross-sectional* (vs single-ticker directional) family tested. Verdict: KILL.

- **Strategy:** when one ETF of the SPY/QQQ/IWM triplet diverges intraday from the beta-implied move of a peer
  (residual z-score of `rb - beta*ra` since session open), fade the spread (long cheap leg / short rich leg),
  exit same session. 2-leg market-neutral relative value.
- **Timeframe:** 5m / 15m / 30m RTH, holds 5-60 min · **Pairs:** QQQ-IWM (1766 days, 2019-06..2026-06),
  SPY-QQQ & SPY-IWM (360 days, 2025-01..2026-06 — the only 3-way overlap; SPY pairs are power-starved).
- **Judge:** DOLLARS net of >=10bp round-trip (2-leg = ~2x single-leg cost). Day-clustered block-bootstrap CI (1000 iter).

## Why it failed (all four pre-registered controls)
1. **2-leg cost survival:** QQQ-IWM gross peaks +2.6bp/t (60min hold); **NET of 10bp = -7.4bp/t, CI95 [-10.75,-3.91] entirely below 0.** SPY pairs net -6 to -10bp/t, all CIs <0.
2. **Microstructure / 1-bar execution lag:** gross +0.73bp at 5m immediate (unexecutable same-bar fill) -> +0.37bp with a realistic 1-bar entry lag (p=0.044, CI bottom -0.003) -> **GONE at 15m+lag (p=0.14) and 30m+lag (p=0.77).** The "reversion" is bid-ask bounce, not signal.
3. **Single-ticker null (SPY-autocorrelation-explains-it):** IWM-alone single-leg gross (+3.85bp) is **LARGER than the entire 2-leg pair gross (+1.84bp)** at the same 30min hold. Cross-asset plumbing adds nothing; it's the single ticker's own (microstructure) reversion. And the single leg itself still **nets -1.15bp, CI [-4.26,+2.31], p=0.159 (NS).**
4. **Regime fragility:** QQQ-IWM net **negative every year 2019-2026** (-5.3 to -12.2bp/t); gross flips negative in 2019/2023/2024.

## Lesson
Cross-sectional RV is the same coin flip as the 15 directional archetypes — only now you pay TWICE the spread to bet on a sub-1bp microstructure bounce that a dumber single-ticker null reproduces for free and that vanishes the instant you can't fill on the signal bar. The dispersion mean-reverts in *price* but not in *dollars net of 2-leg cost*. Consistent with the structural verdict: intraday direction (and cross-sectional direction) on liquid index ETFs is absent net of cost; the premium lives overnight.

## Re-open condition
Only with genuinely new data: order-flow/quote data to model true execution, a wider/less-correlated asset universe where dispersion is real and persistent, or a justified realized 2-leg cost materially below 10bp. **Do NOT re-run on the SPY/QQQ/IWM 5-15m triplet.**

## Artifacts
- `ml/experiments/prosecute_rv_dispersion_20260617.py`
- `ml/experiments/rv_finish_controls.py`
- `ml/experiments/.cache/rv_prosecution_grid.csv`
