"""
EXPERIMENT parity check (branch experiment/intraday-v7-4features).

Proves train/serve parity BY CONSTRUCTION for the 5 V7 candidate columns:
training create_features (ml/train_time_split.py) must equal serving
build_v6_features (ml/server/v6/features.py) given the SAME peer/VIXY context,
on a synthetic completed day. Not promoted, not part of `make test`.

Run: cd ml && ./venv/bin/python experiments/v7_parity_check.py
"""

import os
import sys

ML_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

import numpy as np
import pandas as pd

os.environ.setdefault('POLYGON_API_KEY', 'parity-check-no-network')

from train_time_split import (  # noqa: E402
    create_features,
    _peer_gap_for_day,
    _peer_current_vs_open_for_hour,
    _vixy_ctx_for_day,
)
from server.v6.features import build_v6_features  # noqa: E402

NY = 'America/New_York'
DAY = '2026-01-20'  # Tuesday

V7_COLS = ['range_expansion', 'peer_gap_mean', 'peer_current_vs_open_mean',
           'vix_proxy_relative', 'vixy_gap']

# 12 daily bars; today is index 11 (training requires day_idx >= 10).
DAILY_DATES = ['2026-01-02', '2026-01-05', '2026-01-06', '2026-01-07', '2026-01-08',
               '2026-01-09', '2026-01-12', '2026-01-13', '2026-01-14', '2026-01-15',
               '2026-01-16', DAY]
DAILY_OHLC = [
    (480.0, 484.0, 478.0, 482.0),
    (482.0, 486.0, 481.0, 485.0),
    (485.0, 487.0, 480.0, 481.0),
    (481.0, 483.0, 478.0, 479.0),
    (479.0, 484.0, 478.0, 483.0),
    (483.0, 488.0, 482.0, 487.0),
    (487.0, 489.0, 483.0, 484.0),
    (484.0, 486.0, 481.0, 482.0),
    (488.0, 489.0, 483.0, 484.0),
    (484.0, 498.0, 483.0, 497.0),
    (497.0, 501.0, 496.0, 500.0),
    (506.0, 508.0, 504.5, 504.9),  # today
]
HOURLY_OHLC = [
    (9, 505.8, 507.2, 504.9, 506.6),
    (10, 506.6, 508.0, 506.1, 507.5),
    (11, 507.5, 508.4, 506.8, 507.1),
    (12, 507.1, 507.8, 505.6, 506.0),
    (13, 506.0, 507.0, 505.2, 506.9),
    (14, 506.9, 508.8, 506.5, 508.2),
]
TODAY_IDX = 11
TODAY_OPEN = DAILY_OHLC[TODAY_IDX][0]
PRICE_11AM = 507.1

# A synthetic peer + VIXY so context is non-trivial (not just defaults).
PEER_DAILY_OHLC = [(o * 0.6, h * 0.6, l * 0.6, c * 0.6) for (o, h, l, c) in DAILY_OHLC]
PEER_HOURLY_OHLC = [(hr, o * 0.6, h * 0.6, l * 0.6, c * 0.6) for (hr, o, h, l, c) in HOURLY_OHLC]
# VIXY: 12 bars is too few for the 22-bar window -> exercises BOTH branches by
# building a 30-bar VIXY series whose last 12 dates line up with DAILY_DATES.
VIXY_DATES = pd.bdate_range(end=DAY, periods=30).strftime('%Y-%m-%d').tolist()
_vix_close = list(20 + np.sin(np.arange(30) / 3.0) * 2)
VIXY_OHLC = [(_vix_close[i] - 0.1, _vix_close[i] + 0.3, _vix_close[i] - 0.4, _vix_close[i])
             for i in range(30)]


def training_frames():
    daily_df = pd.DataFrame(
        [{'Open': o, 'High': h, 'Low': l, 'Close': c} for o, h, l, c in DAILY_OHLC],
        index=[pd.Timestamp(d).date() for d in DAILY_DATES])
    peer_daily = pd.DataFrame(
        [{'Open': o, 'High': h, 'Low': l, 'Close': c} for o, h, l, c in PEER_DAILY_OHLC],
        index=[pd.Timestamp(d).date() for d in DAILY_DATES])
    peer_hourly = pd.DataFrame(
        [{'Open': o, 'High': h, 'Low': l, 'Close': c, 'Volume': 1e5}
         for _, o, h, l, c in PEER_HOURLY_OHLC],
        index=[pd.Timestamp(f'{DAY} {hr:02d}:00', tz=NY) for hr, *_ in PEER_HOURLY_OHLC])
    vixy_daily = pd.DataFrame(
        [{'Open': o, 'High': h, 'Low': l, 'Close': c} for o, h, l, c in VIXY_OHLC],
        index=[pd.Timestamp(d).date() for d in VIXY_DATES])
    return daily_df, peer_daily, peer_hourly, vixy_daily


def bars_so_far_df(j):
    rows = HOURLY_OHLC[:j]
    return pd.DataFrame(
        [{'Open': o, 'High': h, 'Low': l, 'Close': c, 'Volume': 1e5}
         for _, o, h, l, c in rows],
        index=[pd.Timestamp(f'{DAY} {hr:02d}:00', tz=NY) for hr, *_ in rows])


def serving_bars():
    daily_bars = [{'o': o, 'h': h, 'l': l, 'c': c, 'v': 1e6,
                   't': int(pd.Timestamp(d).value // 10**6)}
                  for (o, h, l, c), d in zip(DAILY_OHLC, DAILY_DATES)]
    hourly_bars = [{'o': o, 'h': h, 'l': l, 'c': c, 'v': 1e5,
                    't': int(pd.Timestamp(f'{DAY} {hr:02d}:00', tz=NY).value // 10**6)}
                   for hr, o, h, l, c in HOURLY_OHLC]
    peer_daily_bars = [{'o': o, 'h': h, 'l': l, 'c': c, 'v': 1e6,
                        't': int(pd.Timestamp(d).value // 10**6)}
                       for (o, h, l, c), d in zip(PEER_DAILY_OHLC, DAILY_DATES)]
    vixy_bars = [{'o': o, 'h': h, 'l': l, 'c': c, 'v': 1e6,
                  't': int(pd.Timestamp(d).value // 10**6)}
                 for (o, h, l, c), d in zip(VIXY_OHLC, VIXY_DATES)]
    return daily_bars, hourly_bars, peer_daily_bars, vixy_bars


def main():
    daily_df, peer_daily, peer_hourly, vixy_daily = training_frames()
    daily_bars, hourly_bars, peer_daily_bars, vixy_bars = serving_bars()
    day = pd.Timestamp(DAY).date()

    # Build the SAME peer context the training loop builds, per hour.
    all_ok = True
    for j in range(1, len(HOURLY_OHLC) + 1):
        current_hour = HOURLY_OHLC[j - 1][0]

        # --- training context (mirrors create_time_split_samples) ---
        peer_gap = _peer_gap_for_day(peer_daily, day)
        peer_gap_mean = float(np.mean([peer_gap])) if peer_gap is not None else 0.0
        peer_cvo = _peer_current_vs_open_for_hour(peer_daily, peer_hourly, day, current_hour)
        peer_ctx = {
            'gap_mean': peer_gap_mean,
            'current_vs_open_mean': float(np.mean([peer_cvo])) if peer_cvo is not None else 0.0,
        }
        vixy_ctx = _vixy_ctx_for_day(vixy_daily, day)

        p11 = PRICE_11AM if current_hour >= 11 else None
        train_feats = create_features(
            bars_so_far_df(j), TODAY_OPEN,
            daily_df.iloc[TODAY_IDX - 1], daily_df.iloc[TODAY_IDX - 2],
            daily_df, TODAY_IDX, p11, peer_ctx=peer_ctx, vixy_ctx=vixy_ctx)

        # --- serving context: same single peer in the {sym: ...} dicts ---
        peer_today_open = peer_daily_bars[-1]['o']
        # peer close at <= current_hour
        peer_close_now = None
        for hr, o, h, l, c in PEER_HOURLY_OHLC:
            if hr <= current_hour:
                peer_close_now = c * 1.0  # already scaled in PEER_HOURLY_OHLC
        serve_feats, _ = build_v6_features(
            hourly_bars[:j], daily_bars, TODAY_OPEN, current_hour,
            peer_daily={'PEER': peer_daily_bars},
            peer_current={'PEER': (peer_today_open, peer_close_now)},
            vixy_daily=vixy_bars)

        for col in V7_COLS:
            tv, sv = train_feats[col], serve_feats[col]
            if not np.isclose(tv, sv, rtol=1e-9, atol=1e-12):
                all_ok = False
                print(f"  MISMATCH hour {current_hour} {col}: train={tv} serve={sv}")
        if j == len(HOURLY_OHLC):
            print(f"  hour {current_hour} V7 values (train==serve):")
            for col in V7_COLS:
                print(f"    {col:30s} {train_feats[col]:.8f}")

    print()
    print("PARITY:", "PASS — train==serve for all 5 V7 columns at every hour"
          if all_ok else "FAIL — see mismatches above")
    return 0 if all_ok else 1


if __name__ == '__main__':
    sys.exit(main())
