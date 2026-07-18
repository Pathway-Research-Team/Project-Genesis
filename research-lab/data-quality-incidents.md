# Data-Quality Incidents

Formal register of market-data defects found during research. Do NOT silently delete/replace suspect
data — quarantine, record, and report include-vs-exclude effects.

---

## DQI-0001 — SPY 2004-08-05 corrupted HIGH print (Polygon)
- **Discovered:** 2026-07-17, during NSE-0004 Phase-0 reconciliation (MFE distribution inspection).
- **Defect:** the daily HIGH for SPY on 2004-08-05 is a bad tick — it produces a max-favorable-excursion of **+928.6%** vs a same-event terminal (close-based) return of +2.6%. A spurious high ~10× the real price.
- **Detection rule that catches it:** ATR-relative range anomaly — `(high-low)/ATR20 >> 10`, and `high/close-1 > 0.5`.
- **Blast radius (dependency list):** corrupts every PATH-dependent metric that uses intraday high — MFE, intraday drawdown-while-open, MFE-timing. Does NOT affect any CLOSE-based metric — terminal returns, expectancy, hit rates, benchmarks, trailing volatility (the 2004-08-05 close is consistent).
- **Impact on research:** the corrupted MFE fabricated the "+30.9% average non-constructive MFE" statistic that was the empirical foundation of the NSE-0004 options-convexity proposal. On the clean (close-based) distribution the premise fails (skew −0.33). **This single bad tick invalidated an entire hypothesis branch** — the reason path-metric distribution inspection is now mandatory (see metric dictionary).
- **Quarantine:** flag the 2004-08-05 high/low for all path-dependent metrics; retain the close. Cross-vendor confirmation not available in this environment (only Polygon; stooq walled) — flagged by internal ATR-anomaly + distribution checks.
- **Status:** quarantined. Any study using MFE/MAE/intraday-DD must exclude or repair this bar and report the include-vs-exclude delta.

### DQI-0001 CORRECTION + EXPANSION (2026-07-17, from NSE-0005 integrity appendix)
- **Attribution fix:** the corrupt bar is **2004-08-18** (high **1107** when SPY ≈ $110), NOT 2004-08-05. 2004-08-05 was the *event signal date*; its 20-day MFE reached the bad bar at day 9 (2004-08-18).
- **Systematic, not isolated:** an ATR-range-anomaly scan (`(high−low)/ATR20 > 10`) flags **7 corrupt SPY daily bars** in 2004–2008: 2004-03-16, **2004-08-18 (h1107)**, 2004-12-21, 2005-02-17, **2005-05-27 (h1120)**, 2006-01-26, 2008-09-29. Mostly ~10× high spikes (likely vendor decimal glitches). Polygon SPY **highs** in 2004–2006 are contamination-prone.
- **Secondary blast radius:** because lower-band event *target-hit* uses `high >= target`, a bad high can trigger a FALSE early target-hit on any event whose window overlaps a corrupt bar (~2–4 events). Exit price is still the sane target level, so return impact is bounded, but hit-rate/duration are mildly contaminated. **Fix for definitive runs: cap/quarantine highs at e.g. prev_close×1.3 before event detection.** NSE-0005's governor VERDICT is robust to this (driven by close-based relative Sharpe across policies), but a clean re-run should quarantine highs.
- **Cross-vendor confirmation still unavailable** in this environment (Polygon-only; stooq walled).
