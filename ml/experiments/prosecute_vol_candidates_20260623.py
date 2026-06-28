# [edge-prosecutor 2026-06-23] Pre-gate falsification harness for inventor Cycle-02
#   Candidate #2 (scheduled-event vol-crush sell) and Candidate #1 (implied-correlation dispersion).
# Reason: power + data-census + costed-VRP precedent decide whether either can clear CI>0 BEFORE any build.
# Revisit: re-run if pre-2022 SPY chains or QQQ/IWM chains are actually backfilled (changes power census).
# Read-only: trains/promotes nothing; numpy-only block bootstrap mirrors promote_models BOOTSTRAP_ITERS=1000.
import glob, numpy as np

np.random.seed(42)
BOOT = 1000

# ---------------------------------------------------------------------------
# DATA CENSUS — what chains actually exist (binding constraint on both candidates)
# ---------------------------------------------------------------------------
def chain_dates(tkr):
    ds = sorted(int(f.split('_')[2][:8]) for f in glob.glob(f'.cache/optchain_{tkr}_*.parquet'))
    return ds

for t in ['SPY','QQQ','IWM']:
    ds = chain_dates(t)
    dense = [d for d in ds if d>=20220101]
    print(f'{t}: {len(ds)} total chain dates; {len(dense)} in 2022+; span {ds[0]}..{ds[-1]}')

# ---------------------------------------------------------------------------
# REAL FOMC + CPI event dates (point-in-time; scheduled in advance) 2022-2026
# FOMC decision days (8/yr) and CPI release days (monthly). Public schedule.
# ---------------------------------------------------------------------------
FOMC = [  # decision announcement days
 20220126,20220316,20220504,20220615,20220727,20220921,20221102,20221214,
 20230201,20230322,20230503,20230614,20230726,20230920,20231101,20231213,
 20240131,20240320,20240501,20240612,20240731,20240918,20241107,20241218,
 20250129,20250319,20250507,20250618,20250730,20250917,20251029,20251210,
 20260128,20260318,20260429,20260617,
]
CPI = [  # monthly CPI release days (approx, BLS schedule)
 20220112,20220210,20220310,20220412,20220511,20220610,20220713,20220810,20220913,20221013,20221110,20221213,
 20230112,20230214,20230314,20230412,20230510,20230613,20230712,20230810,20230913,20231012,20231114,20231212,
 20240111,20240213,20240312,20240410,20240515,20240612,20240711,20240814,20240911,20241010,20241113,20241211,
 20250115,20250212,20250312,20250410,20250513,20250611,20250715,20250812,20250911,20251015,20251113,20251210,
 20260114,20260211,20260311,20260410,20260513,20260610,
]
events = sorted(set(FOMC+CPI))
print(f'\nEvents (FOMC+CPI) total listed: {len(events)} (FOMC {len(FOMC)}, CPI {len(CPI)})')

spy = set(chain_dates('SPY'))
# An event is USABLE only if we have a chain the trading day BEFORE (entry) AND a chain on/after the print (settle).
# Approx: require a SPY chain within [event-1, event] window present in cache (before-bar) and event present (settle bar).
def usable(ev_list, chainset):
    ok=0
    for e in ev_list:
        # need a chain ON the event day (settle) and at least one chain in cache strictly before within ~4 cal days
        if e in chainset:
            ok+=1
    return ok
print(f'Events with a SPY chain ON the event date (dense-window proxy): {usable(events, spy)} of {len(events)}')
ev_dense = [e for e in events if e>=20220101 and e in spy]
print(f'Events 2022+ with SPY chain present: {len(ev_dense)}')

# ---------------------------------------------------------------------------
# POWER ANALYSIS — can N day-clustered events distinguish a real edge from zero?
# The 45-DTE precedent: n=255 holds 2018-2026 + both crashes and CI STILL includes 0.
# Net edge per unit-risk there was ~+0.014/unit with crash-year variance dominating.
# For event vol-crush: the realized per-event P&L is tail-dominated (hawkish surprise = max loss).
# Simulate: win rate w on a defined-risk fly, credit c (frac of width), loss -(1-c) on breach.
# ---------------------------------------------------------------------------
def block_ci(per_event_pnl, clusters, iters=BOOT):
    # cluster = event id (each event is its own cluster here; resample events with replacement)
    uniq = np.unique(clusters)
    means=[]
    idx_by_c = {c: np.where(clusters==c)[0] for c in uniq}
    for _ in range(iters):
        pick = np.random.choice(uniq, size=len(uniq), replace=True)
        s = np.concatenate([idx_by_c[c] for c in pick])
        means.append(per_event_pnl[s].mean())
    lo,hi = np.percentile(means,[2.5,97.5])
    return per_event_pnl.mean(), lo, hi

print('\n=== POWER: event vol-crush sell, defined-risk fly, credit=0.30W, breach=-0.70W ===')
print('(How big must the TRUE per-event edge be for CI>0 at the available N?)')
for n in [50, 100, 160, 300]:
    for true_win in [0.70, 0.75, 0.80, 0.85]:
        # realized pnl: win -> +0.30, breach -> -0.70 (defined-risk fly net of credit)
        c, L = 0.30, -0.70
        pnl = np.where(np.random.rand(n) < true_win, c, L)
        clusters = np.arange(n)  # one event per cluster
        m, lo, hi = block_ci(pnl, clusters, iters=500)
        edge = true_win*c + (1-true_win)*L
        flag = 'CI>0' if lo>0 else 'CI incl 0'
        if true_win in (0.75,0.80):
            print(f'  n={n:4d} true_win={true_win:.2f} -> E[edge]={edge:+.3f}W  mean={m:+.3f}  CI[{lo:+.3f},{hi:+.3f}] {flag}')
