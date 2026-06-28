"""Find the REAL worst clusters in-sample + quantify the independent-vs-correlation-aware sizing gap.
# [portfolio-risk-architect 2026-06-22] ground the tail in actual data, not just synthetic crashes.
"""
import os, sys
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import condor_plan as CP

def main():
    spy=CP.condor_ror('SPY'); qqq=CP.condor_ror('QQQ')
    days=sorted(set(spy)&set(qqq))
    s=np.array([spy[d] for d in days]); q=np.array([qqq[d] for d in days])
    port=0.5*s+0.5*q
    df=pd.DataFrame({'day':days,'spy':s,'qqq':q,'port':port})

    print("="*78); print("REAL WORST DAYS (full sample) — do the sleeves co-move on the actual bad days?"); print("="*78)
    worst=df.nsmallest(12,'port')
    print(f"  {'day':>10}{'spy_RoR':>9}{'qqq_RoR':>9}{'port':>8}  both_lose")
    for _,r in worst.iterrows():
        print(f"  {int(r.day):>10}{r.spy:>+9.3f}{r.qqq:>+9.3f}{r.port:>+8.3f}  {'YES' if (r.spy<0 and r.qqq<0) else 'no'}")

    print("\n  REAL worst 5-day windows (sum of port RoR):")
    df['roll5']=df['port'].rolling(5).sum()
    w5=df.nsmallest(5,'roll5')[['day','roll5']]
    for _,r in w5.iterrows():
        print(f"    ending {int(r.day)}: 5-day cum RoR = {r.roll5:+.3f}  (×4% = {r.roll5*0.04*100:+.1f}% account)")

    print("\n"+"="*78); print("INDEPENDENT vs CORRELATION-AWARE SIZING (per the 'one stacked macro bet' question)"); print("="*78)
    # Independent: each sleeve sized as if standalone at f/2 -> total f, ignores that both breach together.
    # Corr-aware: treat the worst-case as a SINGLE position. With ~0.8 corr & 100% joint-loss on tail days,
    # the *effective* number of independent bets ~ 1, not 2. Quantify the variance the indep model UNDER-counts.
    # Effective N = (sum w)^2 / (w' R w) with equal weights, R=[[1,rho],[rho,1]]
    for label, sub in [('FULL', df), ('2025-26', df[df.day>=20250000])]:
        ss=sub['spy'].values; qq=sub['qqq'].values
        rho=np.corrcoef(ss,qq)[0,1]
        w=np.array([0.5,0.5]); R=np.array([[1,rho],[rho,1]])
        eff_n=(w.sum()**2)/(w@R@w)
        # naive (assume indep, rho=0): eff_n_naive=2
        port_var=np.var(0.5*ss+0.5*qq); indep_var=0.5**2*np.var(ss)+0.5**2*np.var(qq)
        print(f"  [{label}] rho={rho:+.2f}  effective independent bets={eff_n:.2f} (naive model assumes 2.0)")
        print(f"           realized port variance={port_var:.4f} vs if-independent={indep_var:.4f} "
              f"=> indep model UNDER-states risk by {port_var/indep_var-1:+.0%}")
        # tail: on joint worst days the two are effectively ONE bet of size f (not two of f/2 that diversify)
        cut=np.percentile(0.5*ss+0.5*qq,5); m=(0.5*ss+0.5*qq)<=cut
        print(f"           on worst-5% days: P(both lose)={np.mean((ss[m]<0)&(qq[m]<0)):.0%}  "
              f"=> on the tail it IS one stacked bet; size the PAIR against one budget, not two.\n")

    print("="*78); print("OVER-FITTING THE RECENT REGIME — size to 2025-26, live through the full sample"); print("="*78)
    # If you set f using the 2025-26 'safer' peak (~12-15%) but the true world is the full sample, what DD?
    port_full={d:0.5*spy[d]+0.5*qqq[d] for d in days}
    for f in [0.04, 0.10, 0.12, 0.15]:
        cagr,dd,cdd=CP.run(port_full,f,crash=15)
        print(f"  f={f*100:>4.0f}% (a 2025-26-justified size): on FULL sample maxDD={dd*100:.0f}%, 15d-crash={cdd*100:.0f}%")
    print("  => sizing to the calm recent peak imports drawdown when 2023-style (mean RoR +0.01) returns.")

if __name__=='__main__':
    main()
