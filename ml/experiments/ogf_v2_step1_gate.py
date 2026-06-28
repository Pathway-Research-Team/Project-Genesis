"""
OGF-v2 STEP 1 — KILL-FAST GATE (the inventor's tripwire). Run BEFORE building the full v2 backtest.

Take the EXACT SAME qualifying setups v1 found on TRAIN 2019..2025 (v1's hourly setup selection, default
band 0.30-1.10 ATR). For each setup, replace the 11:00 hourly fill with p_entry_0935 = Open of the 09:35
1-min bar, and recompute GROSS return to the SAME half-gap target T (T = today_open -/+ 0.50*g), entering 09:35.

Report on the same population:
  (a) fraction already AT/PAST target at the 09:35 fill   (v1: 31.2% -> must collapse toward ~0%)
  (b) mean fraction of gap already filled by 09:35         (v1: 36.9% -> must drop to <~10%)
  (c) realized avg_win in ATR units at the 09:35 entry     (v1: 0.135 -> must rise toward >=0.25; floor ~0.20)
GATE: if (c) avg_win does NOT clear ~0.20 ATR -> OGF-v2 is DEAD ON ARRIVAL. Report the 3 numbers and STOP.

Honest method note: STEP 1 isolates ONLY the entry-latency variable. It reuses v1's qualified-setup
population and v1's exit simulation logic, but FILLS at the 09:35 minute open and runs the SAME bracket
(T, S anchored to the new entry) chronologically over the day's 1-min bars from 09:35 to the close. The
gross-return-to-target and avg_win numbers are what STEP 1 demands; full net metrics belong to STEP 2.
"""
import os, sys, importlib.util
import pandas as pd, numpy as np

ROOT = '/Users/caylanwilcox/code/Project-Genesis/ml/experiments'
spec = importlib.util.spec_from_file_location("ogf", f"{ROOT}/backtest_ogf.py")
ogf = importlib.util.module_from_spec(spec); spec.loader.exec_module(ogf)
spec2 = importlib.util.spec_from_file_location("ogf2", f"{ROOT}/backtest_ogf_v2.py")
ogf2 = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(ogf2)

TICKERS = ['SPY', 'QQQ', 'IWM']
FETCH_START, FETCH_END = '2019-06-01', '2025-12-31'
STOP_ATR = ogf2.STOP_ATR     # 0.55 anchored to p_entry (spec STEP 2)
TARGET_FRAC = ogf.TARGET_FRAC  # 0.50, same absolute level as v1

print("Fetching HOURLY (v1 setups) + MINUTE (09:35 fill) + DAILY ...")
hdata, mdata, ddata = {}, {}, {}
for tk in TICKERS:
    hdata[tk] = ogf.fetch_hourly(tk, FETCH_START, FETCH_END)
    ddata[tk] = ogf.fetch_daily(tk, FETCH_START, FETCH_END)
    mdata[tk] = ogf2.fetch_minute(tk, FETCH_START, FETCH_END)
    print(f"  {tk}: hourly={len(hdata[tk])} minute={len(mdata[tk])} daily={len(ddata[tk])}")

# v1 qualifying setups (its exact selection + 11:00 fill), default band
v1_setups = []
for tk in TICKERS:
    v1_setups += ogf.simulate(tk, hdata[tk], ddata[tk], FETCH_START, FETCH_END)
v1df = pd.DataFrame(v1_setups)
print(f"\nv1 qualifying setups (default band, 2019-2025): n={len(v1df)}")

rows = []
skipped = 0
for r in v1_setups:
    tk = r['ticker']; day = r['date']
    mdf = mdata[tk]
    dd = ogf2.minutes_for_day(mdf, day)
    need = ['09:30', '09:31', '09:32', '09:33', '09:34', '09:35']
    bars = {t: ogf2.bar_at(dd, t) for t in need}
    if any(bars[t] is None for t in need):
        skipped += 1
        continue
    today_open = r['today_open']; prev_close = r['prev_close']
    atr_pct = r['atr_pct'] / 100.0
    direction = r['direction']; is_up = (direction == 'SHORT')
    g = abs(today_open - prev_close)
    T = r['T']   # SAME absolute half-gap target level as v1
    p_entry = float(bars['09:35']['Open'])
    # bracket: S anchored to the new 09:35 entry
    if is_up:
        S = p_entry + STOP_ATR * atr_pct * p_entry
    else:
        S = p_entry - STOP_ATR * atr_pct * p_entry
    # chronological exit over 1-min bars from 09:35 to time-exit bar
    te_label = ogf2.time_exit_label(day); te_time = pd.Timestamp(te_label).time()
    ew = dd[(dd.index.time >= pd.Timestamp('09:35').time()) & (dd.index.time <= te_time)]
    te_bar = ogf2.bar_at(dd, te_label)
    if te_bar is None or len(ew) == 0:
        skipped += 1; continue
    ep = er = None
    for ts in ew.index:
        bar = ew.loc[ts]; bo, bh, bl = float(bar['Open']), float(bar['High']), float(bar['Low'])
        if is_up:
            if bo >= S: ep, er = bo, 'stop'; break
            if bl <= T and bh >= S: ep, er = S, 'stop'; break
            if bh >= S: ep, er = S, 'stop'; break
            if bo <= T: ep, er = bo, 'target'; break
            if bl <= T: ep, er = T, 'target'; break
        else:
            if bo <= S: ep, er = bo, 'stop'; break
            if bh >= T and bl <= S: ep, er = S, 'stop'; break
            if bl <= S: ep, er = S, 'stop'; break
            if bo >= T: ep, er = bo, 'target'; break
            if bh >= T: ep, er = T, 'target'; break
    if ep is None:
        ep, er = float(te_bar['Close']), 'time'
    gross = (p_entry - ep) / p_entry if direction == 'SHORT' else (ep - p_entry) / p_entry
    # diagnostics
    entry_drift = (today_open - p_entry) if is_up else (p_entry - today_open)
    frac_gap_gone = entry_drift / g if g > 0 else np.nan
    entry_past_T = (p_entry <= T) if is_up else (p_entry >= T)
    rows.append({'ticker': tk, 'date': day, 'direction': direction,
                 'p_entry_0935': p_entry, 'T': T, 'exit_reason': er,
                 'gross': gross, 'gross_atr': gross / atr_pct if atr_pct else np.nan,
                 'frac_gap_gone': frac_gap_gone, 'entry_past_T': bool(entry_past_T)})

d = pd.DataFrame(rows)
print(f"matched setups with 09:35 minute bars: n={len(d)}  (skipped {skipped} missing-minute days)")

# ---- the three gate numbers ----
a = d['entry_past_T'].mean()
b = d['frac_gap_gone'].mean()
wins = d[d['gross'] > 0]['gross_atr']
c = wins.mean()

print("\n" + "=" * 72)
print("STEP 1 — KILL-FAST GATE RESULT (09:35 minute entry on v1's SAME setups)")
print("=" * 72)
print(f"  population: {len(d)} setups  (v1 baseline was these same setups at 11:00)")
print(f"  (a) fraction already AT/PAST target at 09:35 fill : {a:6.1%}   (v1 11:00: 31.2%  -> want ~0%)")
print(f"  (b) mean fraction of gap filled by 09:35          : {b:6.1%}   (v1 11:00: 36.9%  -> want <~10%)")
print(f"  (c) realized avg_win at 09:35 entry (ATR units)   : {c:+.3f} ATR (v1 11:00: 0.135 -> floor ~0.20)")
print(f"      [context] gross win rate @09:35 = {(d['gross']>0).mean():.1%}  "
      f"avg loss = {d[d['gross']<=0]['gross_atr'].mean():+.3f} ATR  n_wins={len(wins)}")
print("  per-ticker avg_win (ATR):")
for tk in TICKERS:
    sub = d[d['ticker'] == tk]; w = sub[sub['gross'] > 0]['gross_atr']
    print(f"    {tk}: n={len(sub):4d}  avg_win={w.mean():+.3f} ATR  past_T={sub['entry_past_T'].mean():.1%}  "
          f"gap_gone={sub['frac_gap_gone'].mean():.1%}")

GATE_FLOOR = 0.20
if c >= GATE_FLOOR:
    print(f"\n  >>> GATE PASS: avg_win {c:+.3f} ATR >= {GATE_FLOOR} floor. Proceed to STEP 2 full backtest.")
else:
    print(f"\n  >>> GATE FAIL: avg_win {c:+.3f} ATR < {GATE_FLOOR} floor. OGF-v2 DEAD ON ARRIVAL. STOP.")
