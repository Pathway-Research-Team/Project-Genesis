# [calibration-regime-scientist 2026-06-24] PW2 ledger audit: what the live ledger CAN and CANNOT measure for my lane.
# Reason: confirm move-size + calibration are latent (free), and quantify the day-granularity N-accrual the architect flagged.
# Revisit: stable until the Prediction schema gains an actualChange/move column.
import json, math

# --- 1. MANIFEST early extreme-bucket facts (the BACKTEST numbers PW2 would validate LIVE) ---
M = json.load(open('ml/v6_models/MANIFEST.json'))
print("=== MANIFEST early extreme-bucket (BACKTEST, leaked-weight, single OOS 2026-01-01..06-10) ===")
for k in ('spy_intraday_v6.pkl','qqq_intraday_v6.pkl','iwm_intraday_v6.pkl'):
    e = M[k]['holdout_metrics']['early']
    print(f"  {M[k]['ticker']:4s} early acc={e['extreme_bucket_acc']:.3f} "
          f"CI[{e['ci95_low']:.3f},{e['ci95_high']:.3f}] pop_days={e['bucket_population_days']} n_days={e['n_decision_days']}")

# --- 2. LIVE N-accrual: ledger stores ONE decision per (ticker,session,day) (DEFECT B upsert) ---
tickers, sessions = 3, 2
rows_per_day = tickers * sessions  # max 6, but only EXTREME-bucket days log
print("\n=== LIVE N accrual (DEFECT B: one decision per ticker/session/day) ===")
# pop fraction from MANIFEST: ~51-69 extreme days out of 110 decision days = ~0.46-0.63 of sessions are extreme
pop_frac_early = M['spy_intraday_v6.pkl']['holdout_metrics']['early']['bucket_population_days']/110
print(f"  extreme-bucket FREQ (early, SPY backtest) = {pop_frac_early:.2f} of sessions")
trading_days_per_month = 21
for months in (3,6,10):
    td = months*trading_days_per_month
    # per ticker/session: only extreme days accrue a resolved row
    n_per_unit = td * pop_frac_early
    print(f"  {months:2d} mo ({td:3d} trading days): ~{n_per_unit:5.0f} resolved DAY-rows per ticker/session-unit")

# --- 3. Power: day-block CI-low>=0.70 at true p=0.86 needs how many resolved days? (Wilson lower bound) ---
def wilson_low(phat, n, z=1.96):
    if n==0: return 0.0
    d = 1+z*z/n
    c = phat + z*z/(2*n)
    m = z*math.sqrt((phat*(1-phat)+z*z/(4*n))/n)
    return (c-m)/d
print("\n=== days needed for Wilson CI-low>=0.70 at observed p=0.86 (one draw/session) ===")
for n in (20,30,40,50,66):
    print(f"  n={n:3d} -> CI_low={wilson_low(0.86,n):.3f} {'PASS' if wilson_low(0.86,n)>=0.70 else 'fail'}")

# --- 4. What is LATENT in the ledger for MY lane, at zero new plumbing ---
print("\n=== LATENT in ledger (schema.prisma Prediction) for calibration/move-size ===")
print("  probability     -> stored (Decimal 6,4) : stated prob for reliability diagram")
print("  correct         -> stored (Boolean)     : binary outcome for calibration")
print("  referencePrice  -> stored (Decimal 12,4): move denominator")
print("  resolvedPrice   -> stored (Decimal 12,4): realized close")
print("  => realized move = (resolvedPrice-referencePrice)/referencePrice is COMPUTABLE post-hoc, no new column.")
print("  MISSING for move-size: NO ATR/expected-move FEATURE persisted (only the realized outcome).")
