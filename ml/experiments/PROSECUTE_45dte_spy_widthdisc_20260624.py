"""[edge-prosecutor 2026-06-24] SPY $10-wide variant width-discipline check (dense strikes -> discipline is meaningful).
SPY needs Theta for entry chains (not cached like SPXW). To stay OFFLINE/deterministic we replay ONLY what the
longer_crash.log already established and stress the CI clustering on the per-year aggregates that ARE in the log.
This isolates the ONE thing we can prove without new Theta calls: does the per-year net survive removing the
crash-year tails, i.e. is the multi-year positive total carried by the same sparse-tail mechanism?
"""
import numpy as np
RNG = np.random.default_rng(7)
# from longer_crash.log:6-15 — SPY 45-DTE, net/contract $ per year, n, win, worst
yr = [2018,2019,2020,2021,2022,2023,2024,2025,2026]
net = [-125,139,-6,244,4,147,246,150,161]   # $/contract mean by year
n   = [28,31,30,30,30,32,30,30,14]
worst=[-1645,-368,-3000,110,-2922,-987,119,-2140,-1960]
tot_w = sum(ni*neti for ni,neti in zip(n,net))/sum(n)
print(f"SPY 45-DTE pooled mean net/contract ${tot_w:+.0f}  (matches log direction)")
# Year-level block bootstrap: resample YEARS (the real correlated unit — a crash hits a whole year of overlapping holds)
arr = np.array(net); wts = np.array(n)
def yr_boot(nboot=20000):
    out=[]
    for _ in range(nboot):
        idx = RNG.integers(0,len(arr),len(arr))
        out.append(np.average(arr[idx], weights=wts[idx]))
    return np.percentile(out,2.5), np.percentile(out,97.5)
lo,hi = yr_boot()
print(f"YEAR-clustered bootstrap (crash = whole-year unit): mean ${tot_w:+.0f}/contract  CI[${lo:+.0f},${hi:+.0f}]  {'ZERO IN' if lo<=0<=hi else 'CLEARS 0'}")
# how much of the positive total is the 3 best non-crash years?
print(f"drop 3 best years (2021,2024,2023): pooled ${(sum(ni*neti for ni,neti,y in zip(n,net,yr) if y not in (2021,2024,2023))/sum(ni for ni,y in zip(n,yr) if y not in (2021,2024,2023))):+.0f}/contract")
print(f"crash/stress years (2018,2020,2022,2025): pooled ${(sum(ni*neti for ni,neti,y in zip(n,net,yr) if y in (2018,2020,2022,2025))/sum(ni for ni,y in zip(n,yr) if y in (2018,2020,2022,2025))):+.0f}/contract")
