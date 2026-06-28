# [portfolio-risk-architect 2026-06-15] Throwaway: correlation + simultaneous-extreme stacking + multiplier audit
# Reason: quantify the ~0.85 SPY/QQQ/IWM claim and whether 3 extremes = 1 macro bet; audit time/agreement mults in dollars
# Revisit: re-run on real options PnL once chain acquired (currently underlying-move proxy)
import json, math
from collections import defaultdict
from statistics import mean, pstdev

d = json.load(open('ml/experiments/artifacts/calib_movesize_cycle01.json'))
TK = ['SPY','QQQ','IWM']

def pearson(x,y):
    n=len(x); mx=mean(x); my=mean(y)
    cov=sum((a-mx)*(b-my) for a,b in zip(x,y))/n
    sx=pstdev(x); sy=pstdev(y)
    return cov/(sx*sy) if sx>0 and sy>0 else float('nan')

def series_by_day(t,sess):
    return {r['day']: r['move_pct'] for r in d[t][sess]}

print("="*72)
print("(1) REALIZED CO-MOVEMENT — Pearson corr of signed move_pct, holdout 2026-01-01..06-10")
print("="*72)
for sess in ['early','late']:
    s={t:series_by_day(t,sess) for t in TK}
    days=sorted(set(s['SPY'])&set(s['QQQ'])&set(s['IWM']))
    cols={t:[s[t][day] for day in days] for t in TK}
    c_sq=pearson(cols['SPY'],cols['QQQ'])
    c_si=pearson(cols['SPY'],cols['IWM'])
    c_qi=pearson(cols['QQQ'],cols['IWM'])
    avg=(c_sq+c_si+c_qi)/3
    print(f"\n[{sess}] n_days={len(days)}")
    print(f"   SPY-QQQ {c_sq:.3f}   SPY-IWM {c_si:.3f}   QQQ-IWM {c_qi:.3f}   avg {avg:.3f}")
    # effective independent bets via eigenvalue participation ratio of 3x3 corr matrix
    # build matrix, power-iterate-free: solve 3x3 eigen by characteristic approx using numpy-free trace identities
    # For an equicorrelation-ish matrix use closed form: lambda1=1+2*rho_bar, lambda_other=1-rho_bar (approx if equicorr)
    rho=avg
    l1=1+2*rho; l2=1-rho; l3=1-rho
    eff=(l1+l2+l3)**2/(l1*l1+l2*l2+l3*l3)
    print(f"   equicorr approx eigenvalues [{l1:.3f},{l2:.3f},{l3:.3f}] -> effective independent bets = {eff:.2f} of 3")

print("\n"+"="*72)
print("(2) SIMULTANEOUS EXTREME CLUSTERS (extreme prob>=0.75 / <=0.25)")
print("="*72)
def edir(p):
    if p>=0.75: return +1
    if p<=0.25: return -1
    return 0
for sess in ['early','late']:
    by_day=defaultdict(dict)
    for t in TK:
        for r in d[t][sess]:
            e=edir(r['prob'])
            if e: by_day[r['day']][t]=(e,r['label'],r['move_pct'])
    counts=defaultdict(int); same_dir=0; cl3=[]
    for day,dd in by_day.items():
        k=len(dd); counts[k]+=1
        dirs=set(v[0] for v in dd.values())
        if k>=2 and len(dirs)==1: same_dir+=1
        if k==3 and len(dirs)==1:
            corr=sum(1 for v in dd.values() if (v[1]==1)==(v[0]==1))
            cl3.append(corr)
    tot=sum(counts.values())
    print(f"\n[{sess}] days with >=1 extreme = {tot}")
    print(f"   1 fires {counts[1]} | 2 fire {counts[2]} | 3 fire {counts[3]} days")
    print(f"   multi-fire SAME-direction (stacked macro bet) days = {same_dir}")
    if cl3:
        a3=sum(1 for c in cl3 if c==3); w3=sum(1 for c in cl3 if c==0); sp=len(cl3)-a3-w3
        print(f"   3-ticker same-dir clusters n={len(cl3)}: all-3-correct {a3}, all-3-WRONG {w3}, split {sp}")
        print(f"   -> worst-case shared-shock (all 3 wrong same day) = {w3}/{len(cl3)} clusters")

print("\n"+"="*72)
print("(3) MULTIPLIER AUDIT — risk-adjusted-dollar effect; proxy payoff = directional underlying move (pre-premium)")
print("="*72)
def agree_mult(pa,pb):
    if pa>0.5 and pb>0.5: return 1.2
    if pa<0.5 and pb<0.5: return 1.2
    if (pa>0.5)!=(pb>0.5): return 0.6
    return 1.0
def stat(x):
    if not x: return "n=0"
    m=mean(x); sd=pstdev(x); sh=m/sd if sd>0 else float('nan')
    win=sum(1 for v in x if v>0)/len(x)
    return f"n={len(x)} mean={m*100:+.3f}% win={win:.0%} mean/std={sh:.2f}"
print("\n--- AGREEMENT multiplier (prob_a vs prob_b alignment) on TRADED late-extreme signals ---")
for t in TK:
    ea={r['day']:r for r in d[t]['early']}; la={r['day']:r for r in d[t]['late']}
    days=sorted(set(ea)&set(la))
    aligned=[]; conflict=[]; neutral=[]
    for day in days:
        pa,pb=ea[day]['prob'],la[day]['prob']
        if not (pb>=0.75 or pb<=0.25): continue
        called=+1 if pb>=0.75 else -1
        win=(la[day]['label']==1)==(called==1)
        pnl=la[day]['abs_move'] if win else -la[day]['abs_move']
        m=agree_mult(pa,pb)
        (aligned if m==1.2 else conflict if m==0.6 else neutral).append(pnl)
    print(f"  {t} late: ALIGNED  {stat(aligned)}")
    print(f"  {t} late: CONFLICT {stat(conflict)}")
print("\n[TIME-OF-DAY multiplier] NOT auditable here: artifact has no per-bar HOUR (late=hour>=12 lumped).")
print("   Requires re-replay tagging entry hour -> openQuestion.")

print("\n"+"="*72)
print("(4) FRACTIONAL-KELLY WORKED EXAMPLE — per traded late bucket (proxy payoff, pre-premium)")
print("    Kelly f* = (p*b - q)/b  with b = avgWin/avgLoss (odds), p=win rate, q=1-p")
print("    NOTE: 'b' here is on UNDERLYING move proxy. Real sizing must use options-economist")
print("    after-cost avgWin/avgLoss (premium-based). This shows METHOD, not a fundable number.")
print("="*72)
for t in TK:
    la={r['day']:r for r in d[t]['late']}
    wins=[]; losses=[]
    for day,r in la.items():
        pb=r['prob']
        if not (pb>=0.75 or pb<=0.25): continue
        called=+1 if pb>=0.75 else -1
        win=(r['label']==1)==(called==1)
        (wins if win else losses).append(r['abs_move'])
    n=len(wins)+len(losses); p=len(wins)/n
    aw=mean(wins) if wins else 0; al=mean(losses) if losses else 1e-9
    b=aw/al; q=1-p
    kelly=(p*b-q)/b
    print(f"  {t} late: n={n} p={p:.3f} avgWin={aw*100:.3f}% avgLoss={al*100:.3f}% b={b:.2f} "
          f"-> full-Kelly f*={kelly:.2%}  quarter-Kelly={kelly/4:.2%}")

print("\n"+"="*72)
print("(5) CORRELATION-AWARE SHARED BUDGET — 3 simultaneous same-dir late extremes")
print("    Independent treatment: 3 x per-name cap. Correlation-aware: scale to effective bets.")
print("="*72)
rho=0.826
# variance of equal-weight sum of 3 correlated unit positions vs 3 independent
var_corr=3 + 6*rho       # 3 vars + 3 pairs *2 *rho
var_indep=3
infl=math.sqrt(var_corr/var_indep)
print(f"  avg corr rho={rho:.3f}")
print(f"  3-name same-dir cluster portfolio stdev is {infl:.2f}x a 3-independent-bet book")
print(f"  => to hold the SAME risk as ONE independent bet, the 3-name cluster total notional")
print(f"     must be scaled by 1/sqrt(var_corr/1) = {1/math.sqrt(var_corr):.3f} per name "
      f"(vs {1/math.sqrt(1):.3f} naive)")
print(f"  Effective independent bets in a 3-fire day ~= 1.27 (from section 1).")

print("\n"+"="*72)
print("(6) KELLY ON OPTIONS-ECONOMIST AFTER-COST PAYOFF (the FUNDABLE input, not the proxy)")
print("    Source: options-economist expectancy table, BACKTEST-PROXY-IV (UNSOURCED IV)")
print("="*72)
# From options-economist (a) per-trade as multiple of premium. b = avgWin/avgLoss(abs).
cases = {
  'SPY-late weekly (S4)': (0.848, 0.326, 0.412),
  'QQQ-early weekly (S3)': (0.824, 0.331, 0.628),
  'SPY-late 0DTE (S2)':    (0.728, 0.992, 0.523),
  'QQQ-late 0DTE (S2)':    (0.673, 0.961, 0.508),
}
for name,(p,aw,al) in cases.items():
    b=aw/al; q=1-p; kelly=(p*b-q)/b
    print(f"  {name}: p={p:.3f} avgWin={aw:.3f} avgLoss={al:.3f} b={b:.2f} "
          f"full-Kelly={kelly:.2%} quarter-Kelly={max(kelly,0)/4:.2%}")
print("  => On the AFTER-COST options payoff, full-Kelly drops to ~30-65% and is")
print("     IV-dominated; quarter-Kelly ~8-16%. This is the input my sizing rule consumes.")
print("     The 0.16% 'avgLoss' in section 4 is the UNDERLYING move, NOT the option loss")
print("     (options lose ~50% of premium when wrong) -> section-4 Kelly is NOT fundable.")
