# [edge-prosecutor 2026-06-23] Rigorous power: P(CI-low>0) over Monte-Carlo, realistic VRP edge sizes.
import numpy as np
np.random.seed(7)

def power_ci_excl_zero(n, true_win, credit, breach, mc=400, boot=400):
    """Fraction of MC datasets whose event-clustered block-bootstrap CI-low > 0."""
    hits=0
    for _ in range(mc):
        pnl = np.where(np.random.rand(n) < true_win, credit, breach)
        # event-clustered bootstrap = resample the n events with replacement (each its own cluster)
        bmeans = pnl[np.random.randint(0, n, size=(boot, n))].mean(axis=1)
        lo = np.percentile(bmeans, 2.5)
        if lo > 0: hits+=1
    return hits/mc

print("Power = P(event-clustered 95% CI-low > 0).  Mission/gate-equivalent bar.")
print("Modeling defined-risk short fly: WIN=+credit (frac of width W), BREACH=-(1-credit).")
print()
print("Scenario A — GENEROUS credit 0.30W (fly sold rich, like a fat-IV event):")
for n in [40, 60, 80, 160]:
    row=[]
    for w in [0.75, 0.80, 0.85, 0.90]:
        c=0.30; L=-(1-c)
        edge = w*c+(1-w)*L
        p = power_ci_excl_zero(n, w, c, L)
        row.append(f"w={w:.2f}(E={edge:+.3f}):pow={p:.2f}")
    print(f"  n={n:4d}  " + "  ".join(row))

print()
print("Scenario B — REALISTIC thin VRP credit 0.18W (closer to measured 0DTE/45DTE net):")
for n in [40, 60, 80, 160]:
    row=[]
    for w in [0.75, 0.80, 0.85, 0.90]:
        c=0.18; L=-(1-c)
        edge = w*c+(1-w)*L
        p = power_ci_excl_zero(n, w, c, L)
        row.append(f"w={w:.2f}(E={edge:+.3f}):pow={p:.2f}")
    print(f"  n={n:4d}  " + "  ".join(row))

print()
print("Now: distinguish 80% from 70% WIN-RATE on a defined-risk fly (the gate's 0.80 vs CI-low 0.70 spirit):")
print("Test = is observed event win-rate's lower CI >= some bar, n events.")
def winrate_ci_low(n, true_win, boot=400):
    x = (np.random.rand(n) < true_win).astype(float)
    bm = x[np.random.randint(0,n,size=(boot,n))].mean(axis=1)
    return np.percentile(bm,2.5)
for n in [40,60,80,160,300]:
    # power to show win-rate CI-low >= 0.70 when truth is 0.80
    hits=sum(1 for _ in range(400) if winrate_ci_low(n,0.80)>=0.70)/400
    # and false-pass when truth is only 0.70
    fp=sum(1 for _ in range(400) if winrate_ci_low(n,0.70)>=0.70)/400
    print(f"  n={n:4d}  P(CI-low>=0.70 | true=0.80)={hits:.2f}   P(CI-low>=0.70 | true=0.70)={fp:.2f}")
