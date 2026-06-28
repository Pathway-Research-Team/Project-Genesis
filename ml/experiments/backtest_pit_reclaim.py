"""
PiT-Reclaim signal — honest backtest (daily bars, long-only).

# [ml-engineer 2026-06-15] Standalone backtest of inventor's "PiT-Reclaim" signal.
# Reason: certify the leakage gate (entry=Open_{t+1}, frozen ATR, chronological
#         bracket, held-out hygiene) and report REAL gross/net numbers.
# Revisit: stable (experiment; does not touch production trainers or v6_models)

Run:
    export POLYGON_API_KEY=$(grep -E '^NEXT_PUBLIC_POLYGON_API_KEY=' \
        .vercel/.env.production.local | head -1 | cut -d= -f2- | tr -d '"'"'"' ')
    ml/venv/bin/python ml/experiments/backtest_pit_reclaim.py

Data: Polygon daily bars, adjusted=true, sort=asc. Tickers from ml/config.py SWING_TICKERS.
Split: ml/config.py STANDARD_PERIODS. 2026 window is HELD OUT (never used for any fitting).
"""

import os
import sys
import requests
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import SWING_TICKERS, TRAIN_START, TRAIN_END, TEST_START, TEST_END, validate_periods

POLYGON_API_KEY = os.environ["POLYGON_API_KEY"]  # required from env - never hardcode

# --- Signal / bracket constants (VERBATIM from spec) ---------------------------
WARMUP = 60          # require >=60 prior bars
ATR_STOP_MULT = 1.5
ATR_TGT_MULT = 2.5
TIME_BARS = 5        # exit at Close_{t+5} if neither level hit
SLIP_BPS_PER_SIDE = 1.0   # 1 bp per side, 2 bps round-trip
BOUNDARY_PURGE_DAYS = 5    # drop trades whose entry is within 5 trading days of split boundary


# =============================================================================
# DATA
# =============================================================================
def fetch_daily_data(ticker: str, start_date: str, end_date: str) -> pd.DataFrame:
    """Polygon daily bars, adjusted, ascending. Mirrors ml/backtest_v6.py:48."""
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start_date}/{end_date}"
    params = {"adjusted": "true", "sort": "asc", "limit": 50000, "apiKey": POLYGON_API_KEY}
    resp = requests.get(url, params=params, timeout=60)
    data = resp.json()
    if "results" not in data:
        raise RuntimeError(f"No results for {ticker}: {data.get('error') or data.get('status')}")
    df = pd.DataFrame(data["results"])
    df["date"] = pd.to_datetime(df["t"], unit="ms").dt.normalize()
    df = df.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})
    df = df.sort_values("date").set_index("date")
    df = df[["Open", "High", "Low", "Close", "Volume"]]

    # GATE (data integrity): positional SMA/ATR slices assume CONTIGUOUS trading
    # days. The Polygon "starter" plan returns a multi-year hole in QQQ
    # (2004-11..2011-03). Stitching across such a hole produces garbage features
    # and a garbage forward return at the seam. Detect any gap > 10 calendar days
    # and keep ONLY the contiguous block AFTER the last such gap. Then assert no
    # remaining gap exceeds a long weekend/holiday (<=5 cal days).
    idx = df.index
    if len(idx) > 1:
        gaps = (idx[1:] - idx[:-1]).days
        big = [i for i, g in enumerate(gaps) if g > 10]
        if big:
            start_pos = big[-1] + 1  # first bar after the last large gap
            dropped = start_pos
            df = df.iloc[start_pos:]
            print(f"    [{ticker}] dropped {dropped} pre-gap bars; "
                  f"keeping contiguous block from {df.index[0].date()}")
        # final contiguity assertion
        g2 = (df.index[1:] - df.index[:-1]).days
        assert (g2 <= 5).all(), f"{ticker}: residual gap >5d after cleaning: max={g2.max()}d"
    return df


# =============================================================================
# SIGNAL DETECTION  (all features use bars <= t only; explicit positional slices)
# =============================================================================
def _sma(close: np.ndarray, end_inclusive: int, length: int) -> float:
    """mean of close over [end_inclusive-length+1 .. end_inclusive] inclusive."""
    return close[end_inclusive - length + 1: end_inclusive + 1].mean()


def _atr14(high, low, close, t) -> float:
    """ATR14 over TR[t-13..t]; TR_i uses Close_{i-1} only. Window ends at t."""
    trs = []
    for i in range(t - 13, t + 1):
        tr = max(
            high[i] - low[i],
            abs(high[i] - close[i - 1]),
            abs(low[i] - close[i - 1]),
        )
        trs.append(tr)
    return float(np.mean(trs))


def find_signals(df: pd.DataFrame):
    """Return list of dicts: each is a signal bar t satisfying ENTRY conditions.
    Leakage controls noted inline.
    """
    o = df["Open"].to_numpy()
    h = df["High"].to_numpy()
    l = df["Low"].to_numpy()
    c = df["Close"].to_numpy()
    dates = df.index.to_numpy()
    n = len(df)

    signals = []
    # t must be a fully-closed bar with >=60 prior bars AND a next bar t+1 to fill on.
    for t in range(WARMUP, n - 1):
        # GATE 2: trailing means, explicit positional slices.
        sma50_t = _sma(c, t, 50)                       # Close[t-49..t]  (includes t)
        sma50_tm10 = _sma(c, t - 10, 50)               # Close[t-59..t-10]
        sma10_tm1 = _sma(c, t - 1, 10)                 # Close[t-10..t-1] (ends t-1)
        # GATE 3: ATR TR uses Close_{i-1}, window ends at t.
        atr14_t = _atr14(h, l, c, t)

        # ENTRY conditions
        A1 = c[t] > sma50_t
        A2 = sma50_t > sma50_tm10                       # 50d rising
        flush = min(l[t - 3], l[t - 2], l[t - 1])       # min(Low[t-3..t-1])
        B3 = flush < sma10_tm1                           # real short-term flush
        B4 = (c[t] > o[t]) and (c[t] > c[t - 1]) and (c[t] > h[t - 1])  # outside-up reclaim

        if A1 and A2 and B3 and B4:
            signals.append({
                "t": t,
                "signal_date": pd.Timestamp(dates[t]),
                "entry_date": pd.Timestamp(dates[t + 1]),  # GATE 1: fill is next bar
                "atr": atr14_t,                            # frozen at signal time
            })
    return signals


# =============================================================================
# BRACKET SIMULATION  (chronological; stop-first tie-break; frozen ATR)
# =============================================================================
def simulate_trade(df, sig, entry_offset=1):
    """Fill at Open_{t+entry_offset}. Walk bars chronologically; first level
    touched closes the trade. GATE 4. Returns dict or None if no room to fill."""
    o = df["Open"].to_numpy()
    h = df["High"].to_numpy()
    l = df["Low"].to_numpy()
    c = df["Close"].to_numpy()
    dates = df.index.to_numpy()
    n = len(df)
    t = sig["t"]
    atr = sig["atr"]

    entry_idx = t + entry_offset
    if entry_idx >= n:
        return None
    E = o[entry_idx]                       # GATE 1: entry at OPEN of fill bar, never Close_t
    stop = E - ATR_STOP_MULT * atr
    target = E + ATR_TGT_MULT * atr

    # Time exit. Spec: with entry at Open_{t+1}, exit at Close_{t+5} if no level hit
    # => a 5-bar hold (bars entry_idx .. entry_idx+4). Express relative to the ENTRY
    # bar so the +1-bar delay robustness check keeps an identical 5-bar hold (not a
    # truncated window); for entry_offset=1 this equals t+5 exactly.
    last_idx = entry_idx + (TIME_BARS - 1)   # Close at 5th held bar; == t+5 when offset=1
    exit_price = None
    exit_reason = None
    exit_idx = None

    for j in range(entry_idx, min(last_idx, n - 1) + 1):
        hit_stop = l[j] <= stop
        hit_tgt = h[j] >= target
        if hit_stop and hit_tgt:
            # GATE 4: same-bar tie -> STOP first (worst case)
            if o[j] <= stop:               # gap below stop -> fill at open
                exit_price = o[j]
            else:
                exit_price = stop
            exit_reason = "stop"
            exit_idx = j
            break
        if hit_stop:
            exit_price = o[j] if o[j] <= stop else stop  # gap-through fills at open
            exit_reason = "stop"
            exit_idx = j
            break
        if hit_tgt:
            exit_price = o[j] if o[j] >= target else target
            exit_reason = "target"
            exit_idx = j
            break

    if exit_price is None:
        # TIME exit at Close of last_idx (or last available bar if data ends early)
        exit_idx = min(last_idx, n - 1)
        exit_price = c[exit_idx]
        exit_reason = "time"

    gross_ret = (exit_price - E) / E
    # GATE 6 costs: slippage 1bp per side. Long: buy higher, sell lower.
    slip = SLIP_BPS_PER_SIDE / 10000.0
    net_entry = E * (1 + slip)
    net_exit = exit_price * (1 - slip)
    net_ret = (net_exit - net_entry) / net_entry

    return {
        "ticker": sig["ticker"],
        "signal_date": sig["signal_date"],
        "entry_date": pd.Timestamp(dates[entry_idx]),
        "exit_date": pd.Timestamp(dates[exit_idx]),
        "E": E,
        "atr": atr,
        "stop": stop,
        "target": target,
        "exit_price": exit_price,
        "exit_reason": exit_reason,
        "gross_ret": gross_ret,
        "net_ret": net_ret,
        "hold_bars": exit_idx - entry_idx,
    }


def run_trades_no_overlap(df, signals, entry_offset=1):
    """One open position per ticker: skip signals that fire while a position is open."""
    trades = []
    busy_until = -1  # exit_idx of currently open trade
    for sig in signals:
        if sig["t"] + entry_offset <= busy_until:
            continue  # position open -> skip (no stacking)
        tr = simulate_trade(df, sig, entry_offset=entry_offset)
        if tr is None:
            continue
        # mark busy until exit bar index
        exit_idx = df.index.get_loc(tr["exit_date"])
        busy_until = exit_idx
        trades.append(tr)
    return trades


# =============================================================================
# STEP 1 — KILL-FAST: naked forward 5-day return vs unconditional baseline
# =============================================================================
def kill_fast(data, split_date):
    print("\n" + "=" * 78)
    print("STEP 1 — KILL-FAST: conditional fwd-5d return vs unconditional baseline")
    print("=" * 78)
    print("fwd5 = (Close_{t+5} - Open_{t+1}) / Open_{t+1}   [naked, no bracket]")

    cond_train, cond_test = [], []
    uncond_train, uncond_test = [], []

    for ticker, df in data.items():
        o = df["Open"].to_numpy(); c = df["Close"].to_numpy()
        dates = df.index
        n = len(df)
        sigs = find_signals(df)
        sig_t = {s["t"] for s in sigs}

        # Unconditional: every bar t where a t+1 open and t+5 close exist & >=warmup
        for t in range(WARMUP, n - TIME_BARS):
            entry_open = o[t + 1]
            fwd = (c[t + TIME_BARS] - entry_open) / entry_open
            in_test = dates[t + 1] >= split_date  # window by ENTRY date
            (uncond_test if in_test else uncond_train).append(fwd)
            if t in sig_t:
                (cond_test if in_test else cond_train).append(fwd)

    def stats(x):
        x = np.array(x)
        return (len(x), x.mean() * 100 if len(x) else float("nan"),
                np.median(x) * 100 if len(x) else float("nan"))

    rows = [
        ("Conditional (signal)  TRAIN", *stats(cond_train)),
        ("Unconditional (all)   TRAIN", *stats(uncond_train)),
        ("Conditional (signal)  TEST ", *stats(cond_test)),
        ("Unconditional (all)   TEST ", *stats(uncond_test)),
    ]
    print(f"\n{'bucket':<30}{'N':>8}{'mean%':>10}{'median%':>10}")
    for name, n_, m, md in rows:
        print(f"{name:<30}{n_:>8}{m:>10.3f}{md:>10.3f}")

    edge_train = (np.mean(cond_train) if cond_train else 0) - (np.mean(uncond_train) if uncond_train else 0)
    print(f"\nTRAIN edge (cond - uncond mean): {edge_train*100:+.3f}%")
    has_edge = edge_train > 0
    print(f"VERDICT: conditional {'BEATS' if has_edge else 'DOES NOT beat'} unconditional on TRAIN.")
    return has_edge


# =============================================================================
# METRICS
# =============================================================================
def equity_curve_stats(rets):
    """rets: list of per-trade net returns (sequential). 1-unit compounding."""
    if not rets:
        return float("nan"), float("nan")
    eq = np.cumprod(1 + np.array(rets))
    total = eq[-1] - 1.0
    peak = np.maximum.accumulate(eq)
    dd = (eq - peak) / peak
    return total * 100, dd.min() * 100  # max drawdown (most negative)


def trade_metrics(trades, ret_key="net_ret"):
    if not trades:
        return None
    rets = np.array([t[ret_key] for t in trades])
    gross_rets = np.array([t["gross_ret"] for t in trades])
    wins = rets > 0
    win_rate = wins.mean() * 100
    avg = rets.mean() * 100
    med = np.median(rets) * 100
    gross_win = rets[rets > 0].sum()
    gross_loss = -rets[rets < 0].sum()
    pf = (gross_win / gross_loss) if gross_loss > 0 else float("inf")
    expectancy = rets.mean() * 100
    total, mdd = equity_curve_stats(list(rets))
    reasons = {}
    for r in ("target", "stop", "time"):
        reasons[r] = 100.0 * sum(1 for t in trades if t["exit_reason"] == r) / len(trades)
    return {
        "n": len(trades), "win_rate": win_rate, "avg": avg, "med": med,
        "pf": pf, "expectancy": expectancy, "total": total, "mdd": mdd,
        "pct_target": reasons["target"], "pct_stop": reasons["stop"], "pct_time": reasons["time"],
        "avg_gross": gross_rets.mean() * 100,
    }


def fmt_metrics(label, m):
    if m is None:
        return f"{label:<26} (no trades)"
    thin = "  *THIN*" if m["n"] < 30 else ""
    pf = "inf" if m["pf"] == float("inf") else f"{m['pf']:.2f}"
    return (f"{label:<26} N={m['n']:>4}{thin}  win={m['win_rate']:5.1f}%  "
            f"avg(net)={m['avg']:+.3f}%  med={m['med']:+.3f}%  PF={pf:>5}  "
            f"exp={m['expectancy']:+.3f}%  tot={m['total']:+7.1f}%  mddE={m['mdd']:6.1f}%  "
            f"[T/S/Ti={m['pct_target']:.0f}/{m['pct_stop']:.0f}/{m['pct_time']:.0f}]")


# =============================================================================
# MAIN
# =============================================================================
def main():
    validate_periods()
    split_date = pd.to_datetime(TEST_START)
    train_end_dt = pd.to_datetime(TRAIN_END)

    print("=" * 78)
    print("PiT-Reclaim backtest")
    print(f"Periods (ml/config.py): train {TRAIN_START}..{TRAIN_END} | "
          f"HELD-OUT test {TEST_START}..{TEST_END}")
    print(f"Tickers: {SWING_TICKERS}")
    print("=" * 78)

    data = {}
    for ticker in SWING_TICKERS:
        df = fetch_daily_data(ticker, TRAIN_START, TEST_END)
        data[ticker] = df
        print(f"  {ticker}: {len(df)} daily bars  "
              f"({df.index[0].date()} .. {df.index[-1].date()})")

    # ---- STEP 1 ----
    has_edge = kill_fast(data, split_date)
    if not has_edge:
        print("\n>>> STEP 1 failed: no edge over unconditional. STOPPING (not building bracket).")
        return

    # ---- STEP 2: full bracket ----
    print("\n" + "=" * 78)
    print("STEP 2 — FULL BRACKET BACKTEST (entry Open_{t+1}, stop -1.5ATR, tgt +2.5ATR, time t+5)")
    print("=" * 78)

    all_trades = []
    per_ticker = {}
    for ticker, df in data.items():
        sigs = find_signals(df)
        for s in sigs:
            s["ticker"] = ticker
        trades = run_trades_no_overlap(df, sigs, entry_offset=1)
        per_ticker[ticker] = trades
        all_trades.extend(trades)

    # Boundary purge: drop trades whose ENTRY is within 5 trading days of the
    # 2025/2026 split boundary (mirrors label_safe_cutoff idea). GATE 5.
    def boundary_window(df):
        td = df.index
        last_train = td[td <= train_end_dt]
        first_test = td[td >= split_date]
        lo = last_train[-BOUNDARY_PURGE_DAYS] if len(last_train) >= BOUNDARY_PURGE_DAYS else last_train[0]
        hi = first_test[BOUNDARY_PURGE_DAYS - 1] if len(first_test) >= BOUNDARY_PURGE_DAYS else first_test[-1]
        return lo, hi

    purged = 0
    def keep(tr):
        nonlocal purged
        df = data[tr["ticker"]]
        lo, hi = boundary_window(df)
        if lo <= tr["entry_date"] <= hi:
            purged += 1
            return False
        return True

    all_trades = [t for t in all_trades if keep(t)]
    # rebuild per_ticker from purged all_trades
    per_ticker = {tk: [t for t in all_trades if t["ticker"] == tk] for tk in SWING_TICKERS}
    print(f"  Boundary purge: dropped {purged} trade(s) within {BOUNDARY_PURGE_DAYS} "
          f"trading days of split boundary.")

    def split_by_window(trades):
        tr = sorted(trades, key=lambda x: x["entry_date"])
        full = tr
        test = [t for t in tr if t["entry_date"] >= split_date]
        train = [t for t in tr if t["entry_date"] < split_date]
        return full, train, test

    # ---- (a) full history per ticker ----
    print("\n--- (a) FULL HISTORY, per ticker (NET) ---")
    for tk in SWING_TICKERS:
        full, _, _ = split_by_window(per_ticker[tk])
        print(fmt_metrics(tk, trade_metrics(full)))

    # ---- (b) full history pooled ----
    print("\n--- (b) FULL HISTORY, pooled (chronological) ---")
    full_all, train_all, test_all = split_by_window(all_trades)
    print(fmt_metrics("POOLED net", trade_metrics(full_all)))
    mg = trade_metrics(full_all)
    print(fmt_metrics("POOLED (TRAIN only)", trade_metrics(train_all)))
    # gross for context
    print(f"  pooled avg GROSS/trade: {mg['avg_gross']:+.3f}%   (net {mg['avg']:+.3f}%)")

    # ---- (c) held-out 2026 ----
    print("\n--- (c) HELD-OUT 2026 (indicative-only, low N), per ticker + pooled (NET) ---")
    for tk in SWING_TICKERS:
        _, _, test = split_by_window(per_ticker[tk])
        print(fmt_metrics(f"{tk} 2026", trade_metrics(test)))
    print(fmt_metrics("POOLED 2026", trade_metrics(test_all)))

    # ---- ROBUSTNESS: decade sub-periods ----
    print("\n--- ROBUSTNESS: avg net return sign by sub-period (pooled) ---")
    decades = [("2000-2009", "2000-01-01", "2009-12-31"),
               ("2010-2019", "2010-01-01", "2019-12-31"),
               ("2020-2025", "2020-01-01", "2025-12-31")]
    decade_signs = []
    for name, lo, hi in decades:
        lo_d, hi_d = pd.to_datetime(lo), pd.to_datetime(hi)
        sub = [t for t in all_trades if lo_d <= t["entry_date"] <= hi_d]
        m = trade_metrics(sub)
        if m:
            decade_signs.append(np.sign(m["avg"]))
            pf_s = "inf" if m["pf"] == float("inf") else f"{m['pf']:.2f}"
            print(f"  {name}: N={m['n']:>4}  avg(net)={m['avg']:+.3f}%  "
                  f"win={m['win_rate']:.1f}%  PF={pf_s}")
        else:
            print(f"  {name}: no trades")

    # ---- ROBUSTNESS: +1 bar delay (entry Open_{t+2}) ----
    print("\n--- ROBUSTNESS: +1 extra bar delay (entry Open_{t+2}) pooled (NET) ---")
    delay_trades = []
    for ticker, df in data.items():
        sigs = find_signals(df)
        for s in sigs:
            s["ticker"] = ticker
        dt = run_trades_no_overlap(df, sigs, entry_offset=2)
        delay_trades.extend([t for t in dt if keep_simple(t, data, train_end_dt, split_date)])
    md = trade_metrics(delay_trades)
    print(fmt_metrics("POOLED +1bar", md))

    # ---- VERDICT ----
    print("\n" + "=" * 78)
    print("FALSIFICATION CHECK & VERDICT")
    print("=" * 78)
    pooled = trade_metrics(full_all)
    dead = []
    if pooled["pf"] <= 1.05:
        dead.append(f"pooled net PF {pooled['pf']:.2f} <= 1.05")
    if pooled["expectancy"] <= 0:
        dead.append(f"expectancy {pooled['expectancy']:+.3f}% <= 0")
    if len(set(decade_signs)) > 1:
        dead.append("avg-return sign FLIPS across decades")
    if md and md["expectancy"] <= 0:
        dead.append(f"+1-bar delay expectancy {md['expectancy']:+.3f}% <= 0 (edge cliffs)")

    print(f"Pooled net: PF={pooled['pf']:.2f}  expectancy={pooled['expectancy']:+.3f}%  "
          f"win={pooled['win_rate']:.1f}%  N={pooled['n']}")
    if pooled["win_rate"] >= 80:
        print("!! WIN RATE >= 80% on a 1.67:1 bracket — LEAKAGE RED FLAG, re-audit before trusting.")
    if dead:
        print("VERDICT: DEAD / NO-GO. Reasons: " + "; ".join(dead))
    else:
        print("VERDICT: passes falsification screen (see numbers above for GO/NO-GO judgment).")


def keep_simple(tr, data, train_end_dt, split_date):
    df = data[tr["ticker"]]
    td = df.index
    last_train = td[td <= train_end_dt]
    first_test = td[td >= split_date]
    lo = last_train[-BOUNDARY_PURGE_DAYS] if len(last_train) >= BOUNDARY_PURGE_DAYS else last_train[0]
    hi = first_test[BOUNDARY_PURGE_DAYS - 1] if len(first_test) >= BOUNDARY_PURGE_DAYS else first_test[-1]
    return not (lo <= tr["entry_date"] <= hi)


if __name__ == "__main__":
    main()
