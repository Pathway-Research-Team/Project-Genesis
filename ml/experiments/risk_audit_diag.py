"""Diagnostic: WHY is the condor mean RoR/day so high (+0.10 to +0.15)? Is it real or geometry?
# [portfolio-risk-architect 2026-06-22] sanity-check the per-trade economics behind the Kelly sweep.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import condor_plan as CP

def yr(d): return d // 10000

def stats(name, arr):
    a = np.array(arr)
    p5 = np.percentile(a, 5); cvar = a[a <= p5].mean()
    print(f"  {name:<14} n={len(a):>4} mean={a.mean():+.4f} win={np.mean(a>0):.0%} "
          f"med={np.median(a):+.3f} avgW={a[a>0].mean():+.3f} avgL={(a[a<0].mean() if (a<0).any() else 0):+.3f} "
          f"min={a.min():+.3f} p5={p5:+.3f} CVaR5={cvar:+.3f}")

def main():
    spy = CP.condor_ror('SPY'); qqq = CP.condor_ror('QQQ')
    days = sorted(set(spy) & set(qqq))
    port = {d: 0.5*spy[d]+0.5*qqq[d] for d in days}

    print("=== Per-day RoR (return-on-risk = net/(width-credit)) distribution ===")
    print("    RoR=+1 means you kept the FULL credit-vs-risk; RoR can be large if credit is a big frac of width.\n")
    for nm, dct in [('SPY', spy), ('QQQ', qqq), ('PORT', port)]:
        stats(nm+' full', list(dct.values()))
    print()
    for y in [2022,2023,2024,2025,2026]:
        sub = [port[d] for d in days if yr(d)==y]
        if sub: stats(f'PORT {y}', sub)

    print("\n=== What does a WINNING condor RoR look like? (credit/(width-credit)) ===")
    # reconstruct credits to see the credit-to-risk ratio that drives RoR magnitude
    import premium_sell_0dte as PS, iron_condor as IC
    PS.TICKER='SPY'; mins=PS.spy_minute()
    byday={int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index() for k,v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    creds=[]; risks=[]; w=PS.WIDTH; otm=0.003
    for day in [d for d in PS.odte_days('2025-01-01','2026-06-10') if d in byday]:
        spot=PS.spot_at(byday[day],PS.ENTRY)
        pch=PS.chain_0945(day); cch=IC.call_chain('SPY',day)
        if pch.empty or cch.empty or not(spot>0): continue
        pk=np.sort(pch['strike'].values); ck=np.sort(cch['strike'].values)
        pb=pk[pk<=spot*(1-otm)]; ca=ck[ck>=spot*(1+otm)]
        if len(pb)==0 or len(ca)==0: continue
        sP=pb[-1]; lP=pk[pk<=sP-w]; sC=ca[0]; lC=ck[ck>=sC+w]
        if len(lP)==0 or len(lC)==0: continue
        lP=lP[-1]; lC=lC[0]
        cp=IC.spread(pch,sP,lP); cc=IC.spread(cch,sC,lC)
        if cp is None or cc is None or cp<=0 or cc<=0: continue
        tot=cp+cc; risk=w-tot
        if risk<=0: continue
        creds.append(tot); risks.append(risk)
    creds=np.array(creds); risks=np.array(risks)
    print(f"  SPY 2025-26: n={len(creds)} total-credit mean={creds.mean():.3f} (put+call) on width={w}")
    print(f"  implied risk(width-credit) mean={risks.mean():.3f}  credit/risk(win RoR) mean={(creds/risks).mean():.3f}")
    print(f"  => a winning day returns ~{(creds/risks).mean()*100:.0f}% of risk; a max-loss day returns -100%.")
    print(f"  breakeven win-rate for RoR>0: lose 1 per (credit/risk) wins => need win>{1/(1+ (creds/risks).mean()):.0%}")

if __name__=='__main__':
    main()
