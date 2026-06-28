# [live-replication-analyst 2026-06-16] Throwaway data-quality + cron-window audit (R13). Imported by nothing.
# Reason: quantify cron timing skew, split-adjust reference mismatch, free-tier delay exposure for the live ledger.
# Revisit: re-run if vercel.json cron schedule or predictionLedger reference/resolution policy changes.
#
# READ-ONLY analysis. No DB writes, no serving/training/ledger edits. Numbers cite file:line.

# ---- 1. CRON WINDOW MATH (vercel.json) ----
# log:      "0 14-21 * * 1-5"  -> top of hour, 14:00..21:00 UTC, Mon-Fri
# backfill: "15 21 * * 1-5"    -> 21:15 UTC, Mon-Fri
# ET in June 2026 = UTC-4 (EDT).
def utc_to_et(h): return (h - 4) % 24
log_hours_utc = list(range(14, 22))   # 14..21 inclusive
log_hours_et  = [utc_to_et(h) for h in log_hours_utc]
print("LOG cron UTC hours:", log_hours_utc)
print("LOG cron ET  hours:", log_hours_et)   # expect 10..17
print("BACKFILL 21:15 UTC -> ET:", utc_to_et(21), ":15  (17:15 ET, 1h15m after 16:00 close)")

# RTH = 09:30-16:00 ET. log fires hourly at :00 from 10:00..17:00 ET.
# EARLY head: hour<=11 -> Target A (close vs today_open). Earliest log capture = 10:00 ET.
# LATE  head: hour>=12 -> Target B (close vs 11am). hour-11 emits prob_b=0.5 (NO_TRADE).
# Idempotent per (ticker,session,trading_day): only the FIRST extreme capture per session/day persists.
print()
print("ISSUE A: log cron starts 10:00 ET but 09:30-10:00 first-half-hour signals are never sampled.")
print("ISSUE B: idempotency = first extreme of the session wins; a 10:00 ET early-session prob>=0.75")
print("         locks the row even if the 11:00 ET re-read would have been neutral (or vice-versa).")
print("         -> the LIVE-logged probability is the EARLIEST extreme of the session, not the serving-")
print("            decision-bar probability the backtest scores. Possible LIVE vs BACKTEST entry-point skew.")

# ---- 2. SPLIT-ADJUST REFERENCE MISMATCH ----
# reference_price stored at LOG time:
#   today_open  = snapshot day.o  (predict_server fetch_intraday_snapshot)  -> RAW price on that day
#   price_11am  = 11:00 hourly bar close (features.py:48-52)                -> RAW price on that day
# resolution close at BACKFILL time:
#   fetchPolygonClose -> /v1/open-close/{t}/{date}?adjusted=true (predictionLedger.ts:171) -> ADJUSTED close
# Same-day adjusted==raw (no split yet), so TODAY's backfill is fine.
# HAZARD: if a split for SPY/QQQ/IWM occurs AFTER trading_day but BEFORE backfill runs late, or if a row
# stays unresolved across a split (findUnresolvedLedger resolves "today + any prior"), the adjusted close is
# split-rescaled while reference_price is the raw pre-split price -> realizedDirection sign can FLIP silently.
print()
print("ISSUE C (latent): reference_price=RAW (snapshot/11am bar) vs resolution close=adjusted=true.")
print("  Same trading day: equal (no split) -> currently SAFE.")
print("  Cross-split unresolved row: adjusted close rescaled, raw reference not -> SILENT sign corruption.")
print("  ETFs split rarely but it is unguarded; flag to database. Mitigate: store adjusted-consistent ref,")
print("  OR resolve same-day-only and stamp the split multiplier.")

# ---- 3. FREE-TIER ~15-MIN DELAY ----
# Free Polygon ~15-min delayed (RESEARCH_TEAM ground truth). The LOG cron reads /trading_directions which
# reads the snapshot. The logged probability/reference are computed from data ~15min stale vs wall clock.
# For the EOD-close OUTCOME this is immaterial (close is final by backfill 17:15 ET).
# For the (future) dollar/options layer the 15-min delay is an ENTRY-PRICE parity risk (options-economist owns).
print()
print("ISSUE D: 15-min delay does NOT bias the EOD-close directional ledger (close is final at backfill).")
print("  It DOES threaten any future signal-bar OPTION entry-price parity -> route to options-economist.")

# ---- 4. VIXY-as-VIX ----
print()
print("ISSUE E: VIXY proxy (predict_server.py:2216-2245) is DISPLAY-ONLY, not in the 29-feature path.")
print("  Regime thresholds (vix_change >=10/>=5/>=-2) are unvalidated round numbers AND semantically wrong:")
print("  VIXY (VIX-futures ETF, contango-decaying) != VIX index; a % change in VIXY != a VIX level.")
print("  Downstream win-rate exposure TODAY = ZERO (display card only). Becomes real ONLY if a VIXY-regime")
print("  feature is ever wired into serving (calibration seat flagged the same). No ledger exposure now.")
