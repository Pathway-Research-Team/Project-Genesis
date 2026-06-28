# [ml-engineer 2026-06-19] Walk-forward report tables from wf_v6_results_20260619.json.
# VALIDATION ONLY. Prints durability table (Deliverable 1) + feature A/B table (Deliverable 2).
import json, os
import numpy as np

HERE = os.path.dirname(__file__)
R = json.load(open(os.path.join(HERE, 'wf_v6_results_20260619.json')))
TICKERS = ['SPY', 'QQQ', 'IWM']
YEARS = ['2021', '2022', '2023', '2024', '2025']


def cell(ev):
    a = ev['highconf_acc']
    return (f"{a*100:5.1f}% n={ev['n_highconf']:3d}/{ev['highconf_days']}d "
            f"[{ev['ci_lo']*100:4.1f},{ev['ci_hi']*100:4.1f}]")


print("=" * 110)
print("DELIVERABLE 1 — WALK-FORWARD DURABILITY (CURRENT 29-feature de-leaked model, EARLY head, Target A close>open)")
print("Per-prediction high-conf (prob>=0.75 / <=0.25). CI95 = day-clustered bootstrap. n = high-conf predictions / distinct days.")
print("=" * 110)
hdr = f"{'Year':6}"
for t in TICKERS:
    hdr += f" | {t:^34}"
print(hdr)
print("-" * 110)
base = R['baseline']
for y in YEARS:
    row = f"{y:6}"
    for t in TICKERS:
        ev = base.get(y, {}).get(t)
        row += " | " + (cell(ev) if ev else "      n/a                         ")
    print(row)

print("\nPer-ticker mean high-conf accuracy across 2021-2025 (baseline):")
for t in TICKERS:
    accs = [base[y][t]['highconf_acc'] for y in YEARS if t in base.get(y, {})]
    print(f"  {t}: mean={np.mean(accs)*100:.1f}%  min={np.min(accs)*100:.1f}%  max={np.max(accs)*100:.1f}%  "
          f"(all years >=80%: {all(a>=0.80 for a in accs)})")
allaccs = [base[y][t]['highconf_acc'] for y in YEARS for t in TICKERS if t in base.get(y, {})]
print(f"  ALL 15 folds: mean={np.mean(allaccs)*100:.1f}%  min={np.min(allaccs)*100:.1f}%  "
      f">=80%: {sum(a>=0.80 for a in allaccs)}/15  >=85%: {sum(a>=0.85 for a in allaccs)}/15")

print("\n2022 BEAR-YEAR STRESS TEST (baseline):")
for t in TICKERS:
    ev = base['2022'][t]
    print(f"  {t}: {ev['highconf_acc']*100:.1f}%  (n={ev['n_highconf']}, CI95 [{ev['ci_lo']*100:.1f}, {ev['ci_hi']*100:.1f}])  "
          f"overall={ev['overall_acc']*100:.1f}%")

print("\n" + "=" * 110)
print("DELIVERABLE 2 — OPENING-RANGE FEATURE A/B (baseline vs +or_momentum/or_position/or_breakout)")
print("Same folds. Delta = with_or high-conf acc − baseline high-conf acc (percentage points).")
print("=" * 110)
wor = R['with_or']
print(f"{'Year':6} {'Ticker':7} {'baseline':>10} {'with_OR':>10} {'delta_pp':>9} {'base_n':>7} {'or_n':>6}")
print("-" * 60)
wins = {t: 0 for t in TICKERS}
total_delta = []
year_better = {y: 0 for y in YEARS}
for y in YEARS:
    for t in TICKERS:
        b = base.get(y, {}).get(t)
        w = wor.get(y, {}).get(t)
        if not b or not w:
            continue
        d = (w['highconf_acc'] - b['highconf_acc']) * 100
        total_delta.append(d)
        if d > 0:
            wins[t] += 1
            year_better[y] += 1
        print(f"{y:6} {t:7} {b['highconf_acc']*100:9.1f}% {w['highconf_acc']*100:9.1f}% {d:+8.1f}  "
              f"{b['n_highconf']:7d} {w['n_highconf']:6d}")
print("-" * 60)
print(f"\nMean delta across all 15 folds: {np.mean(total_delta):+.2f} pp  (median {np.median(total_delta):+.2f} pp)")
print(f"Folds where +OR improved: {sum(d>0 for d in total_delta)}/15")
print("Per-ticker folds improved by +OR:", {t: f"{wins[t]}/5" for t in TICKERS})
print("Per-year folds improved by +OR (need >=3 years with net improvement):",
      {y: f"{year_better[y]}/3" for y in YEARS})
years_net_better = sum(1 for y in YEARS
                       if np.mean([(wor[y][t]['highconf_acc']-base[y][t]['highconf_acc'])
                                   for t in TICKERS if t in base.get(y, {}) and t in wor.get(y, {})]) > 0)
print(f"\nYears with NET positive mean delta (avg over 3 tickers): {years_net_better}/5")
print("VERDICT GATE: +feature raises high-conf accuracy in >=3 of 5 test years?  ->",
      "YES (adopt as feature)" if years_net_better >= 3 else "NO (redundant -> use as POST-PREDICTION GATE)")
