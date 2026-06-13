"""
Unit Tests: V6 train/serve feature parity (R3/R4/R5)

[backend 2026-06-12] New test: serving build_v6_features must equal the training
feature computation (ml/train_time_split.py) for all 29 columns on a completed
historical day, and must never read today's daily close (the label).
Reason: serving had three divergences — streaks/volatility_5d read daily_bars[-1]
(label leak on historical days), mean_reversion_signal used a gap bucket instead
of training's -prev_body, and the daily-bar minimum (3) silently zeroed the
multi-day features the deployed scalers expect populated.
Revisit: stable; re-derive the training replica below if features are retrained.

The training-side computation in this file is copied/adapted from
ml/train_time_split.py:89-210 (calculate_multi_day_features + create_features).
"""

import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from server.v6.features import build_v6_features

NY = 'America/New_York'
DAY = '2026-01-20'  # Tuesday

MODELS_DIR = Path(__file__).resolve().parents[2] / 'v6_models'

# Fallback = the 29 feature names produced by ml/server/v6/features.py, in the
# order train_time_split.py saves them into the pickle. Used only if sklearn/xgboost
# version skew blocks reading feature_cols out of the pickle.
FEATURE_COLS_FALLBACK = [
    'time_pct', 'gap', 'gap_size', 'gap_direction', 'prev_return', 'prev_range',
    'prev_body', 'prev_bullish', 'current_vs_open', 'current_vs_open_direction',
    'position_in_range', 'range_so_far_pct', 'above_open', 'near_high',
    'gap_filled', 'morning_reversal', 'last_hour_return', 'bullish_bar_ratio',
    'first_hour_return', 'return_3d', 'return_5d', 'volatility_5d',
    'mean_reversion_signal', 'consecutive_up', 'consecutive_down',
    'current_vs_11am', 'above_11am', 'is_monday', 'is_friday',
]


def load_pickle_feature_cols():
    """Read feature_cols out of the deployed pickle.

    Tries a tolerant unpickler that stubs sklearn/xgboost classes it cannot
    import (version skew must not block reading the plain feature_cols list).
    Falls back to FEATURE_COLS_FALLBACK if even that fails.
    """
    pkl = MODELS_DIR / 'spy_intraday_v6.pkl'

    class _Stub:
        def __init__(self, *args, **kwargs):
            pass

        def __setstate__(self, state):
            pass

    class _TolerantUnpickler(pickle.Unpickler):
        def find_class(self, module, name):
            try:
                return super().find_class(module, name)
            except Exception:
                return _Stub

    try:
        with open(pkl, 'rb') as f:
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                data = _TolerantUnpickler(f).load()
        return list(data['feature_cols']), 'pickle'
    except Exception:
        return list(FEATURE_COLS_FALLBACK), 'fallback'


# =============================================================================
# Training feature computation — copied/adapted from ml/train_time_split.py
# =============================================================================

def training_calculate_multi_day_features(daily_df, day_idx):
    """Verbatim adaptation of ml/train_time_split.py:89-133"""
    features = {}
    if day_idx < 10:
        return {'return_3d': 0, 'return_5d': 0, 'volatility_5d': 0,
                'mean_reversion_signal': 0, 'consecutive_up': 0, 'consecutive_down': 0}

    close_today = daily_df.iloc[day_idx - 1]['Close']

    for days, name in [(3, '3d'), (5, '5d')]:
        if day_idx > days:
            close_past = daily_df.iloc[day_idx - days - 1]['Close']
            features[f'return_{name}'] = (close_today - close_past) / close_past
        else:
            features[f'return_{name}'] = 0

    # Volatility
    returns = []
    for i in range(1, min(6, day_idx)):
        if day_idx - i - 1 >= 0:
            c1 = daily_df.iloc[day_idx - i]['Close']
            c2 = daily_df.iloc[day_idx - i - 1]['Close']
            returns.append((c1 - c2) / c2)
    features['volatility_5d'] = np.std(returns) if len(returns) >= 3 else 0

    # Mean reversion
    prev_return = (daily_df.iloc[day_idx - 1]['Close'] - daily_df.iloc[day_idx - 1]['Open']) / daily_df.iloc[day_idx - 1]['Open']
    features['mean_reversion_signal'] = -prev_return

    # Consecutive
    consecutive_up = 0
    consecutive_down = 0
    for i in range(1, min(6, day_idx)):
        if daily_df.iloc[day_idx - i]['Close'] > daily_df.iloc[day_idx - i]['Open']:
            if consecutive_down == 0:
                consecutive_up += 1
            else:
                break
        elif daily_df.iloc[day_idx - i]['Close'] < daily_df.iloc[day_idx - i]['Open']:
            if consecutive_up == 0:
                consecutive_down += 1
            else:
                break
    features['consecutive_up'] = consecutive_up
    features['consecutive_down'] = consecutive_down

    return features


def training_create_features(bars_so_far, today_open, prev_day, prev_prev_day,
                             daily_df, day_idx, price_11am=None):
    """Verbatim adaptation of ml/train_time_split.py:136-210"""
    current_bar = bars_so_far.iloc[-1]
    current_price = current_bar['Close']

    high_so_far = bars_so_far['High'].max()
    low_so_far = bars_so_far['Low'].min()

    hours_since_open = (current_bar.name.hour - 9) + (current_bar.name.minute / 60)
    time_pct = min(max(hours_since_open / 6.5, 0), 1)

    prev_close = prev_day['Close']
    prev_open = prev_day['Open']
    prev_high = prev_day['High']
    prev_low = prev_day['Low']

    gap = (today_open - prev_close) / prev_close
    prev_return = (prev_close - prev_prev_day['Close']) / prev_prev_day['Close']
    prev_range = (prev_high - prev_low) / prev_close
    prev_body = (prev_close - prev_open) / prev_open
    range_so_far = max(high_so_far - low_so_far, 0.0001)

    features = {
        'time_pct': time_pct,
        'gap': gap,
        'gap_size': abs(gap),
        'gap_direction': 1 if gap > 0 else (-1 if gap < 0 else 0),
        'prev_return': prev_return,
        'prev_range': prev_range,
        'prev_body': prev_body,
        'prev_bullish': 1 if prev_close > prev_open else 0,
        'current_vs_open': (current_price - today_open) / today_open,
        'current_vs_open_direction': 1 if current_price > today_open else (-1 if current_price < today_open else 0),
        'position_in_range': (current_price - low_so_far) / range_so_far,
        'range_so_far_pct': range_so_far / today_open,
        'above_open': 1 if current_price > today_open else 0,
        'near_high': 1 if (high_so_far - current_price) < (current_price - low_so_far) else 0,
        'gap_filled': 1 if (gap > 0 and low_so_far <= prev_close) or (gap <= 0 and high_so_far >= prev_close) else 0,
        'morning_reversal': 1 if (gap > 0 and current_price < today_open) or (gap < 0 and current_price > today_open) else 0,
    }

    # Momentum
    if len(bars_so_far) >= 2:
        features['last_hour_return'] = (current_price - bars_so_far['Close'].iloc[-2]) / bars_so_far['Close'].iloc[-2]
    else:
        features['last_hour_return'] = 0

    bullish_bars = sum(1 for i in range(len(bars_so_far)) if bars_so_far['Close'].iloc[i] > bars_so_far['Open'].iloc[i])
    features['bullish_bar_ratio'] = bullish_bars / len(bars_so_far)

    # First hour
    if len(bars_so_far) >= 1:
        features['first_hour_return'] = (bars_so_far['Close'].iloc[0] - today_open) / today_open
    else:
        features['first_hour_return'] = 0

    # Multi-day
    multi_day = training_calculate_multi_day_features(daily_df, day_idx)
    features.update(multi_day)

    # 11 AM features
    if price_11am is not None:
        features['current_vs_11am'] = (current_price - price_11am) / price_11am
        features['above_11am'] = 1 if current_price > price_11am else 0
    else:
        features['current_vs_11am'] = 0
        features['above_11am'] = 0

    # Day of week
    features['is_monday'] = 1 if current_bar.name.dayofweek == 0 else 0
    features['is_friday'] = 1 if current_bar.name.dayofweek == 4 else 0

    return features


# =============================================================================
# Synthetic completed historical day
# =============================================================================

# 12 trading days (training requires day_idx >= 10); today is index 11.
DAILY_DATES = ['2026-01-05', '2026-01-06', '2026-01-07', '2026-01-08', '2026-01-09',
               '2026-01-12', '2026-01-13', '2026-01-14', '2026-01-15', '2026-01-16',
               '2026-01-19', DAY]

# (Open, High, Low, Close). Yesterday and the day before are up days, the day
# before those is down (-> consecutive_up = 2). Today's daily bar is BEARISH
# (close 504.9 < open 506.0): on a completed historical day that close is the
# label, so any code reading it leaks. Gap = (506-500)/500 = 1.2% > 1%, which
# the retired bucket formula would have mapped to mean_reversion_signal = -1.
DAILY_OHLC = [
    (480.0, 484.0, 478.0, 482.0),
    (482.0, 486.0, 481.0, 485.0),
    (485.0, 487.0, 480.0, 481.0),
    (481.0, 483.0, 478.0, 479.0),
    (479.0, 484.0, 478.0, 483.0),
    (483.0, 488.0, 482.0, 487.0),
    (487.0, 489.0, 483.0, 484.0),
    (484.0, 486.0, 481.0, 482.0),
    (488.0, 489.0, 483.0, 484.0),   # down
    (484.0, 498.0, 483.0, 497.0),   # up
    (497.0, 501.0, 496.0, 500.0),   # up (yesterday)
    (506.0, 508.0, 504.5, 504.9),   # today (close = the label)
]

# Today's hourly bars, 9:00-14:00 ET (inside training's 9:00-16:30 slice)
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
PRICE_11AM = 507.1  # close of the 11:00 bar (training get_price_at_hour)


def make_daily_df():
    """Training-side daily frame (train_time_split.py uses Open/High/Low/Close)"""
    return pd.DataFrame(
        [{'Open': o, 'High': h, 'Low': l, 'Close': c} for o, h, l, c in DAILY_OHLC],
        index=[pd.Timestamp(d).date() for d in DAILY_DATES],
    )


def make_daily_bars():
    """Serving-side daily bars (what fetch_daily_bars returns; today last)"""
    return [
        {'o': o, 'h': h, 'l': l, 'c': c, 'v': 1000000,
         't': int(pd.Timestamp(d).value // 10**6)}
        for (o, h, l, c), d in zip(DAILY_OHLC, DAILY_DATES)
    ]


def make_hourly_bars():
    """Serving-side hourly bars for today"""
    return [
        {'o': o, 'h': h, 'l': l, 'c': c, 'v': 100000,
         't': int(pd.Timestamp(f'{DAY} {hr:02d}:00', tz=NY).value // 10**6)}
        for hr, o, h, l, c in HOURLY_OHLC
    ]


def make_bars_so_far_df(j):
    """Training-side bars_so_far frame: first j hourly bars"""
    rows = HOURLY_OHLC[:j]
    return pd.DataFrame(
        [{'Open': o, 'High': h, 'Low': l, 'Close': c, 'Volume': 100000}
         for _, o, h, l, c in rows],
        index=[pd.Timestamp(f'{DAY} {hr:02d}:00', tz=NY) for hr, *_ in rows],
    )


class TestFeatureParity:
    """Serving output must equal training output for all 29 columns"""

    @pytest.mark.parametrize('j', range(1, len(HOURLY_OHLC) + 1))
    def test_all_29_features_match_training(self, j):
        daily_df = make_daily_df()
        current_hour = HOURLY_OHLC[j - 1][0]

        # Training side (train_time_split.py:252-257 replay loop)
        p11 = PRICE_11AM if current_hour >= 11 else None
        expected = training_create_features(
            make_bars_so_far_df(j), TODAY_OPEN,
            daily_df.iloc[TODAY_IDX - 1], daily_df.iloc[TODAY_IDX - 2],
            daily_df, TODAY_IDX, p11,
        )

        # Serving side
        served, served_p11 = build_v6_features(
            make_hourly_bars()[:j], make_daily_bars(), TODAY_OPEN, current_hour,
        )

        feature_cols, _ = load_pickle_feature_cols()
        assert set(expected.keys()) == set(feature_cols)
        for name in feature_cols:
            assert served[name] == pytest.approx(expected[name], rel=1e-9, abs=1e-12), (
                f"hour {current_hour}: {name} serving={served[name]} training={expected[name]}"
            )
        if current_hour >= 11:
            assert served_p11 == pytest.approx(PRICE_11AM)

    def test_feature_names_match_pickle_feature_cols(self):
        """The serving feature-name set must equal the pickle's feature_cols.

        The pickle is opened ONLY to read the feature_cols list (tolerant
        unpickler); if version skew blocks even that, the hardcoded 29 names
        from ml/server/v6/features.py are used and reported.
        """
        feature_cols, source = load_pickle_feature_cols()
        served, _ = build_v6_features(
            make_hourly_bars(), make_daily_bars(), TODAY_OPEN, 14,
        )
        assert len(feature_cols) == 29, f"(feature_cols from {source})"
        assert set(served.keys()) == set(feature_cols), (
            f"(feature_cols from {source}) diff: {set(served.keys()) ^ set(feature_cols)}"
        )

    def test_mean_reversion_signal_is_negative_prev_body(self):
        """R4: training formula -((prev_c - prev_o) / prev_o), not a gap bucket"""
        served, _ = build_v6_features(
            make_hourly_bars(), make_daily_bars(), TODAY_OPEN, 14,
        )
        prev_o, prev_c = DAILY_OHLC[TODAY_IDX - 1][0], DAILY_OHLC[TODAY_IDX - 1][3]
        assert served['mean_reversion_signal'] == pytest.approx(-((prev_c - prev_o) / prev_o))
        # Gap here is +1.2%; the retired bucket formula would have returned -1
        assert served['mean_reversion_signal'] != -1

    def test_todays_daily_bar_never_leaks_into_features(self):
        """R3: changing today's daily h/l/c (the label) must not move streaks,
        volatility_5d, or any other feature except via today's open (unchanged)."""
        hourly = make_hourly_bars()
        base = make_daily_bars()

        flipped = [dict(b) for b in base]
        flipped[-1]['h'] = 999.0
        flipped[-1]['l'] = 1.0
        flipped[-1]['c'] = 999.0  # today bullish instead of bearish

        f_base, _ = build_v6_features(hourly, base, TODAY_OPEN, 14)
        f_flip, _ = build_v6_features(hourly, flipped, TODAY_OPEN, 14)

        assert f_base == f_flip
        # And the streaks start at YESTERDAY: two up days then a down day
        assert f_base['consecutive_up'] == 2
        assert f_base['consecutive_down'] == 0

    def test_six_daily_bars_returns_none(self):
        """R5: fewer than 7 daily bars -> None (flows into NO_TRADE abort)"""
        result = build_v6_features(
            make_hourly_bars(), make_daily_bars()[-6:], TODAY_OPEN, 14,
        )
        assert result is None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
