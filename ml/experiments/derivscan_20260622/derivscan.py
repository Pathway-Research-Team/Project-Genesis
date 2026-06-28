# [options-economist 2026-06-22] Derivatives-inefficiency structural scan (throwaway; nothing imports/trains/serves this)
# Reason: rate skew/term/dispersion/VVOL/event/VRP REAL vs EFFICIENT vs NEEDS-DATA from cached VIX panel + Theta SPY chains
# Revisit: stable — re-run only if new single-name chains acquired (dispersion) or earnings-IV panel built (event vol)
#
# DATA SOURCES (all cached, point-in-time honest):
#   ml/experiments/.cache/vix_termstructure.parquet   VIX/VIX9D/VIX3M/VVIX  1990-2026 (clean 2011-2026 for VVIX)
#   ml/experiments/.cache/optchain_SPY_*.parquet       1056 days real Theta EOD chains (bid/ask/iv/gamma/OI)
#   ml/experiments/.cache/daily_SPY_2018_2026.parquet  SPY daily for realized-vol / VRP
#
# KEY MEASURED NUMBERS (reproduced in the bash blocks of this session):
#   VIX in contango (VIX<VIX3M):              92.3% of days; median VIX/VIX3M 0.884 (~12.6% gross roll-down/2mo)
#   VRP (VIX_t - fwd 21d realized vol):        mean +3.57 vol pts, 81% positive, skew -3.75, worst -66.5 (Mar2020)
#   ATM SPY 30-DTE option rel bid/ask:         ~0.6%/leg (NOT the killer at 30d); 0DTE ATM ~20%/leg (killer at 0DTE)
#   Long-vol-in-calm (VVIX<25% + contango):    net +0.236 vol-pt/5d gross, +0.111 drop-top-20, NEGATIVE 2009/10/19/22
#     -> VVOL gate adds nothing: "VIX bottom-25% only" (+0.503) beats the VVOL-gated version => low-VIX mean-reversion,
#        not vol-of-vol mispricing. Dies in vol-points before the option wedge; loses in the one bear year (2022).
#
# VERDICT TABLE (see final report). Single highest-conviction lead = single-name vs index IMPLIED-vol DISPERSION,
#   which the program has NEVER tested (prior 'dispersion' work was REALIZED-vol cross-sectional RV, killed).
#   Kill-fast experiment specified in the report. Requires NEW-ACQUISITION: single-name option chains (Theta covers it).
print("scan reproduced inline in session bash blocks; this file is the provenance stub")
