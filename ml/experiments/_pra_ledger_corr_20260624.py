# [portfolio-risk-architect 2026-06-24] Throwaway: quantify correlation-driven effective sample size
# Reason: the PW2 go-live ledger logs one row per (ticker,session,day) across SPY/QQQ/IWM; if the three
#         are ~0.85 correlated, three rows on a shock day are ONE bet -> live N inflates the apparent
#         precision and the dollar/drawdown picture. Measure realized corr on REAL cached daily bars.
# Revisit: throwaway; numbers feed the seat verdict only.
import pandas as pd, numpy as np
T=['SPY','QQQ','IWM']
px={t:pd.read_parquet(f'ml/experiments/.cache/daily_{t}_2018_2026.parquet') for t in T}
# Align on a shared index. The parquet has no explicit date col; rows are chronological & same length.
n=min(len(px[t]) for t in T)
# Intraday close-vs-open return (the EARLY Target A direction basis) and close-to-close.
co={t:(px[t]['Close'].values[:n]-px[t]['Open'].values[:n])/px[t]['Open'].values[:n] for t in T}  # close-vs-open
cc={t:np.diff(np.log(px[t]['Close'].values[:n])) for t in T}                                      # close-to-close

def corr_block(d, label):
    df=pd.DataFrame(d)
    c=df.corr()
    print(f"\n[{label}] pairwise correlation (n={len(df)} days)")
    print(c.round(3).to_string())
    # average off-diagonal correlation
    rho=(c.values.sum()-3)/6
    # direction-agreement on the SIGN (what the ledger actually scores: was direction right)
    sgn=np.sign(df.values)
    agree=[]
    for i in range(3):
        for j in range(i+1,3):
            agree.append((sgn[:,i]==sgn[:,j]).mean())
    print(f"  avg off-diag corr rho = {rho:.3f}")
    print(f"  pairwise SIGN-agreement = {np.round(agree,3)}  (mean {np.mean(agree):.3f})")
    # Effective independent observations under equicorrelation: N_eff = N * (1)/(1 + (k-1)*rho_sign_excess)
    # Use the binary-outcome correlation of CORRECTNESS proxied by sign-agreement excess over 0.5.
    return rho, np.mean(agree)

rho_co, agree_co = corr_block(co,'close-vs-open (EARLY Target A basis)')
rho_cc, agree_cc = corr_block(cc,'close-to-close')

# --- Effective sample size for the win-rate CI ---
# The live ledger resolves a BINARY correct/incorrect per (ticker,session,day). On a given session the
# three tickers' correctness are correlated because the underlying move is shared. The variance of the
# pooled win-rate estimator with k=3 correlated Bernoulli draws per day, intra-day correlation r_b:
#   Var(pooled) = p(1-p)/(k*D) * (1 + (k-1)*r_b)   for D days
# vs naive Var = p(1-p)/(k*D). The variance inflation factor (design effect) = 1 + (k-1)*r_b.
# We estimate r_b (binary correctness corr) by the excess sign-agreement: pairs agree at rate a,
# under independence agree-rate = p^2+(1-p)^2. For a fair proxy use the close-vs-open sign agreement.
def design_effect(agree, p_assumed=0.85):
    # Map pairwise outcome-agreement to phi (binary correlation) for two Bernoulli(p):
    # P(agree) = 1 - 2p(1-p)(1-phi)  =>  phi = 1 - (1-P_agree)/(2 p (1-p))
    pq=p_assumed*(1-p_assumed)
    phi = 1 - (1-agree)/(2*pq)
    phi=max(min(phi,1.0),0.0)
    de = 1 + 2*phi  # k=3 -> (k-1)=2
    return phi, de

# Note: SIGN agreement of RETURNS != agreement of model-CORRECTNESS, but on shock days the model is
# right/wrong together precisely because direction is shared -> this is a conservative LOWER bound on
# the correctness correlation, hence a lower bound on the design effect.
for label,a in [('close-vs-open',agree_co),('close-to-close',agree_cc)]:
    phi,de=design_effect(a)
    print(f"\n[{label}] return-sign-agreement={a:.3f} -> implied outcome phi (proxy, p=.85) = {phi:.3f}"
          f"  => variance design-effect (k=3) = {de:.2f}")
    print(f"    => 3 correlated tickers/day carry the info of ~{3/de:.2f} independent tickers/day")

# --- Translate to calendar time for the pre-registered gate (CI-low>=0.70 on a day-block basis) ---
# Pre-registered gate (intraday-honest-baseline): pop>=30 distinct days. ~6 rows/day (3 tickers x 2 sessions).
# A normal-approx 95% half-width of 0.10 around p=0.85 needs N_eff = (1.96^2 * p(1-p))/0.10^2.
for p in (0.85,0.82,0.80):
    need_neff = (1.96**2 * p*(1-p))/(0.075**2)  # half-width 0.075 to land CI-low ~0.075 below point
    phi,de=design_effect(agree_co, p)
    # rows/day=6 but only 3 independent units/session-day after de; 2 sessions -> independent units/day:
    indep_per_day = (3/de)*2
    days = need_neff/indep_per_day
    print(f"\np={p}: need ~{need_neff:.0f} EFFECTIVE resolved rows for +/-0.075 CI."
          f"  indep units/day ~= {indep_per_day:.2f}  => ~{days:.0f} trading days (~{days/21:.1f} months)")

print("\n"+"="*72)
print("SHARED-SHOCK / STACKED-BET QUANTIFICATION (why 3 rows != 3 independent bets)")
print("="*72)
# On days where SPY moves >= x%, how often do QQQ & IWM move SAME direction and similar magnitude?
# This is the 'three simultaneous extreme calls = one macro bet' risk the inventor proposal flags.
spy=co['SPY']; qqq=co['QQQ']; iwm=co['IWM']
for thr in (0.005,0.01,0.015):
    big = np.abs(spy)>=thr
    nb=big.sum()
    if nb==0: continue
    same_qqq=(np.sign(qqq[big])==np.sign(spy[big])).mean()
    same_iwm=(np.sign(iwm[big])==np.sign(spy[big])).mean()
    all3=((np.sign(qqq[big])==np.sign(spy[big]))&(np.sign(iwm[big])==np.sign(spy[big]))).mean()
    # mean co-move magnitude of the OTHER two on SPY-big days
    print(f"\nSPY |close-vs-open| >= {thr:.1%}  ({nb} days, {nb/len(spy):.1%} of sample)")
    print(f"  QQQ same dir {same_qqq:.1%}   IWM same dir {same_iwm:.1%}   ALL-3 aligned {all3:.1%}")
    print(f"  mean |QQQ|={np.abs(qqq[big]).mean():.2%}  mean |IWM|={np.abs(iwm[big]).mean():.2%}  (SPY mean {np.abs(spy[big]).mean():.2%})")

# Worst-case single-day book loss: independent sizing vs correlation-aware, at a fixed per-ticker stop.
# Current scheme caps EACH ticker at 50% notional; with 3 tickers that is 150% gross notional, and the
# spec/code size each INDEPENDENTLY (INVENTOR_PROPOSALS.md:23). On an aligned shock all three hit stop.
STOP={'SPY':0.0033,'QQQ':0.0045,'IWM':0.0060}  # predict_server.py:3730-3732 underlying stops
# But the TRADED instrument is options (the economist's after-cost payoff). A long 0DTE/short-dated
# option loses ~50-100% of premium when the underlying gaps against it past the stop. Model the book as
# fraction-of-capital-at-risk. Take a illustrative per-ticker risk allocation r (fraction of equity).
for r in (0.10,0.15,0.25):
    # Independent view assumes losses uncorrelated: book vol ~ r*sqrt(3) (diversified).
    indep_worst = r*np.sqrt(3)
    # Correlation-aware: on an aligned shock day all three lose together -> additive.
    # Fraction of aligned-shock days (SPY>=1%) where all 3 align:
    big=np.abs(spy)>=0.01
    all3=((np.sign(qqq[big])==np.sign(spy[big]))&(np.sign(iwm[big])==np.sign(spy[big]))).mean()
    corr_worst = r*3*all3 + r*np.sqrt(3)*(1-all3)  # blend: aligned days additive, else diversified
    print(f"\nper-ticker risk r={r:.0%}: 'independent' book-loss proxy ~{indep_worst:.0%} of equity; "
          f"correlation-aware (aligned-shock additive) ~{corr_worst:.0%}  (all-3-align on >=1% days = {all3:.0%})")
