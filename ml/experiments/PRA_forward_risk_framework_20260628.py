# [portfolio-risk-architect 2026-06-28] Forward-ledger risk framework (Cycle 04): both per-trade dollar leads dead -> nothing to size.
# Reason: re-derive correlation-aware effective-N -> calendar-days-to-gate, shared-shock flag stats, correlated-maxDD reader spec.
# Revisit: stable until the R13 live ledger accrues rows OR a NEW single-name forward edge survives the gate.
#
# READ-ONLY / GENERATIVE. CACHED daily bars only (ml/experiments/.cache/daily_{SPY,QQQ,IWM}_2018_2026.parquet).
# All numbers BACKTEST-provenance, eval window 2018-09-04..2026-06 (n=1956 sessions). ZERO live R13 rows -> NO dollar/Sharpe/maxDD ships.
import pandas as pd, numpy as np
CACHE='ml/experiments/.cache'
T=['SPY','QQQ','IWM']
d={t:pd.read_parquet(f'{CACHE}/daily_{t}_2018_2026.parquet') for t in T}
# close-vs-open intraday return = the Target-A outcome surface (the directional thing the model bets)
co={t:((d[t]['Close']-d[t]['Open'])/d[t]['Open']).rename(t) for t in T}
R=pd.concat(co.values(),axis=1).dropna(); R.columns=T
N=len(R); recent=R.iloc[-500:]
print(f"=== SAMPLE: n={N} sessions, recent=last 500 ===\n")

print("--- (A) CORRELATION / EFFECTIVE-N (close-vs-open directional outcome) ---")
def pearson(X): 
    return {f'{a}-{b}': round(float(X[a].corr(X[b])),3) for i,a in enumerate(T) for b in T[i+1:]}
def signagree(X):
    s=np.sign(X.values)
    out={}
    for i,a in enumerate(T):
        for j in range(i+1,len(T)):
            out[f'{T[i]}-{T[j]}']=round(float((s[:,i]==s[:,j]).mean()),3)
    return out
pe=pearson(R); pe5=pearson(recent); sa=signagree(R); sa5=signagree(recent)
print(f"  Pearson(returns) full : {pe}")
print(f"  Pearson(returns) 500d : {pe5}")
print(f"  Sign-agreement   full : {sa}")
print(f"  Sign-agreement   500d : {sa5}")
rho_ret=np.mean(list(pe.values())); rho5=np.mean(list(pe5.values()))
agree=np.mean(list(sa.values())); agree5=np.mean(list(sa5.values()))
# phi correlation of signs for ~symmetric marginals: phi = 2*agree-1
phi=2*agree-1; phi5=2*agree5-1
print(f"  mean Pearson rho: full {rho_ret:.3f} / 500d {rho5:.3f}")
print(f"  mean sign-agree : full {agree:.3f} / 500d {agree5:.3f}  -> sign-phi: full {phi:.3f} / 500d {phi5:.3f}")
k=3
# Design effect for the mean of k correlated binary correctness indicators = 1+(k-1)*rho_corr.
# We bracket rho_corr between the raw sign-phi (upper, all-or-nothing co-movement) and the
# certified 6/24 correctness-corr band that yielded DEFF 1.34-1.48.
for label,rho in [('raw sign-phi full',phi),('raw sign-phi 500d',phi5),('certified-low (DEFF1.34)',0.17),('certified-high (DEFF1.48)',0.24)]:
    deff=1+(k-1)*rho; neff_per_session=k/deff
    print(f"  rho_corr={rho:+.3f} [{label}] -> DEFF={deff:.2f} -> {neff_per_session:.2f} indep units / (session,3 tickers)")

print("\n--- (B) effective-N -> CALENDAR TRADING DAYS to gate-grade +/-0.075 CI around p=0.82 ---")
z=1.96; hw=0.075; p=0.82
Neff_need=z*z*p*(1-p)/(hw*hw)
print(f"  N_eff required = z^2*p(1-p)/hw^2 = {z}^2*{p}*{1-p}/{hw}^2 = {Neff_need:.1f} INDEPENDENT correct/incorrect outcomes")
for indep_per_day,desc in [(2.0,'charge-conservative ~2 indep/day (per-session collapse)'),
                           (1.4,'raw-directional DEFF (~1.4 indep/session)'),
                           (4.0,'optimistic both-sessions ~4 indep/day (6/24 read)')]:
    days=Neff_need/indep_per_day
    print(f"  @ {indep_per_day} indep/day [{desc}]: ~{days:.0f} trading days (~{days/21:.1f} cal months) for the POOLED-book point estimate")
print("  NOTE: this is the POOLED-book precision. The BINDING gate is PER-TICKER-HEAD (>=2/3 clear,")
print("        CI-low>=0.70). Each head's extreme bucket fires intermittently (MANIFEST pop 51-69 / ~110d")
print("        ~0.55/ticker/session/day), so per-head certification ~8-10 months/head (PW2 condition, ARCHITECT_LOG 6/24).")

print("\n--- (C) SHARED-SHOCK FLAG: all-3-aligned on high-|move| days (the stacked macro bet) ---")
for thr in [0.005,0.01,0.015]:
    big=R[R['SPY'].abs()>=thr]
    s=np.sign(big.values); allsame=(np.abs(s.sum(axis=1))==3).mean()
    bigr=recent[recent['SPY'].abs()>=thr]; sr=np.sign(bigr.values); allsame5=(np.abs(sr.sum(axis=1))==3).mean()
    print(f"  |SPY co|>={thr*100:.1f}% : {len(big):4d} days ({len(big)/N*100:4.1f}% of sample) -> all-3-aligned {allsame*100:5.1f}% (full) / {allsame5*100:5.1f}% (500d, n={len(bigr)})")
allany=(np.abs(np.sign(R.values).sum(axis=1))==3).mean()
print(f"  all-3-aligned on ANY day (baseline): {allany*100:.1f}%")

print("\n--- (D) ILLUSTRATIVE correlated-book bad-day loss vs independent (per-ticker risk r) ---")
for r in [0.10,0.15]:
    indep=r*np.sqrt(3)          # if 3 independent sleeves (sqrt-of-N variance)
    aligned=r*3*0.99            # shared-shock: ~99% aligned on the move days that cause DD -> additive
    print(f"  r={r*100:.0f}%/ticker: independent-model bad-day ~{indep*100:.0f}% vs correlation-aware aligned ~{aligned*100:.0f}%  (understatement {aligned/indep:.2f}x)")
