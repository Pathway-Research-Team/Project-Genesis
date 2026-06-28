# [ml-engineer 2026-06-19] Walk-forward sample builder — produces EARLY/late sample frames
# with optional opening-range block, from cached daily + (minute-resampled) hourly bars.
# Reason: mirror create_time_split_samples (train_time_split.py:233-287) but driven by the
#   walk-forward data layer and with the new OR feature toggle. VALIDATION ONLY.
# Revisit: throwaway.

import pandas as pd
import numpy as np

import wf_v6_lib_20260619 as L


def build_samples(ticker, daily_df, hourly_df, minute_df, start_date, end_date, with_or=False):
    """Return (early_df, late_df). Mirrors create_time_split_samples exactly, plus an
    optional opening-range (9:30-10:00 minute) feature block when with_or=True.

    Each row carries 'date' so we can day-cluster CIs and count distinct trading days.
    """
    start = pd.to_datetime(start_date).date()
    end = pd.to_datetime(end_date).date()
    early, late = [], []
    trading_days = sorted(set(hourly_df.index.date))

    daily_dates = list(daily_df.index)
    daily_idx_map = {d: i for i, d in enumerate(daily_dates)}

    # pre-index minute by date for OR window lookups
    if with_or and minute_df is not None and not minute_df.empty:
        min_by_date = {d: g for d, g in minute_df.groupby(minute_df.index.date)}
    else:
        min_by_date = {}

    for day in trading_days:
        if day < start or day > end:
            continue
        if day not in daily_idx_map:
            continue
        day_idx = daily_idx_map[day]
        if day_idx < 10:
            continue

        today = daily_df.loc[day]
        prev_day = daily_df.iloc[day_idx - 1]
        prev_prev_day = daily_df.iloc[day_idx - 2]
        today_open = today['Open']
        today_close = today['Close']
        target_bullish = 1 if today_close > today_open else 0
        price_11am = L.get_price_at_hour(hourly_df, day, 11)
        target_above_11am = 1 if (price_11am and today_close > price_11am) else 0

        day_start = pd.Timestamp(day).tz_localize('America/New_York').replace(hour=9, minute=0)
        day_end = pd.Timestamp(day).tz_localize('America/New_York').replace(hour=16, minute=30)
        day_bars = hourly_df[(hourly_df.index >= day_start) & (hourly_df.index <= day_end)]
        if len(day_bars) < 2:
            continue

        # opening-range minute window (9:30-10:00) for this day
        or_window = None
        if with_or:
            mday = min_by_date.get(day)
            if mday is not None:
                or_window = mday[(mday.index.time >= pd.Timestamp('09:30').time()) &
                                 (mday.index.time < pd.Timestamp('10:00').time())]

        for j in range(1, len(day_bars) + 1):
            bars_so_far = day_bars.iloc[:j]
            current_hour = bars_so_far.iloc[-1].name.hour
            p11 = price_11am if current_hour >= 11 else None
            feats = L.create_features(bars_so_far, today_open, prev_day, prev_prev_day, daily_df, day_idx, p11)
            if with_or:
                cur_price = bars_so_far.iloc[-1]['Close']
                feats.update(L.opening_range_block(or_window, cur_price))
            feats['target_bullish'] = target_bullish
            feats['target_above_11am'] = target_above_11am
            feats['date'] = day
            if current_hour <= 11:
                early.append(feats)
            elif current_hour >= 12:
                late.append(feats)

    return pd.DataFrame(early), pd.DataFrame(late)
