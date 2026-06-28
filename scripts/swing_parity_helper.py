#!/usr/bin/env python
"""Swing parity helper — emit the Python backtest's exit for given dip signals.

Reuses the VALIDATED engine: ml/experiments/confluence/engine.py (fetch_daily, label_forward
mechanics) + indicators.py (atr / sma200 / z20). For each requested {ticker} it:
  1. fetches the same daily bars engine.load_all() uses (fetch_daily + _trim_to_contiguous),
  2. computes indicators, finds bars where the dip-in-uptrend rule fires
     (Close > SMA200 AND z20 < -2),
  3. replays the EXACT label_forward long bracket at each such bar (tp=0.5, sl=2.0, H=10),
     recording entry, exit_reason, exit_price, gross_return (2bp COST handled separately).

Output: JSON list of {ticker, signal_date, entry_date, exit_date, exit_reason, exit_price,
gross_return} to stdout — the ground truth the TS replayBracket is asserted against.

Run:  ml/venv/bin/python scripts/swing_parity_helper.py SPY QQQ IWM
Reads POLYGON_API_KEY from env (engine.py requires it).
"""
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONFLUENCE = os.path.join(ROOT, 'ml', 'experiments', 'confluence')
sys.path.insert(0, CONFLUENCE)

import numpy as np  # noqa: E402
import engine as ENG  # noqa: E402
import indicators as IND  # noqa: E402

TP_ATR = 0.5
SL_ATR = 2.0
HORIZON = 10


def replay_at(df, atr, t):
    """EXACT engine.label_forward long bracket at signal bar t -> dict or None (no fit)."""
    o = df['Open'].values
    h = df['High'].values
    l = df['Low'].values
    c = df['Close'].values
    idx = df.index
    n = len(df)
    if t + 1 >= n or np.isnan(atr[t]):
        return None
    last = min(t + HORIZON, n - 1)
    if t + 1 > last:
        return None
    entry = o[t + 1]
    tgt = entry + TP_ATR * atr[t]
    stp = entry - SL_ATR * atr[t]
    exit_px = None
    exit_reason = None
    exit_j = None
    for j in range(t + 1, last + 1):
        if o[j] <= stp:
            exit_px, exit_reason, exit_j = o[j], 'stop', j; break
        if l[j] <= stp and h[j] >= tgt:
            exit_px, exit_reason, exit_j = stp, 'stop', j; break
        if l[j] <= stp:
            exit_px, exit_reason, exit_j = stp, 'stop', j; break
        if o[j] >= tgt:
            exit_px, exit_reason, exit_j = o[j], 'target', j; break
        if h[j] >= tgt:
            exit_px, exit_reason, exit_j = tgt, 'target', j; break
    if exit_px is None:
        exit_px, exit_reason, exit_j = c[last], 'time', last
    gross = (exit_px - entry) / entry
    return {
        'signal_date': str(idx[t].date()),
        'entry_date': str(idx[t + 1].date()),
        'exit_date': str(idx[exit_j].date()),
        'exit_reason': exit_reason,
        'exit_price': float(exit_px),
        'entry_price': float(entry),
        'gross_return': float(gross),
    }


def main():
    tickers = sys.argv[1:] or ['SPY', 'QQQ', 'IWM']
    out = []
    for tk in tickers:
        df = ENG._trim_to_contiguous(ENG.fetch_daily(tk))
        series_start = str(df.index[0].date())  # trimmed series start: TS must seed ATR from here
        ind = IND.compute(df)
        atr = IND.atr(df, 14).values
        close = df['Close']
        sma200 = ind['sma200']
        z20 = ind['z20']
        fires = (close > sma200) & (z20 < -2)
        fire_idx = np.where(fires.fillna(False).values)[0]
        for t in fire_idx:
            r = replay_at(df, atr, int(t))
            if r is None:
                continue  # forward window doesn't fit (too recent) -> skip
            r['ticker'] = tk
            r['series_start'] = series_start
            out.append(r)
    json.dump(out, sys.stdout)


if __name__ == '__main__':
    main()
