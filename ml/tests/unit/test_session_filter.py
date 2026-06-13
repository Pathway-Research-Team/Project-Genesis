"""
Unit Tests: Serving session-window filter (R2 train/serve parity)

[backend 2026-06-12] New test: hourly bars must be filtered to training's
9:00-16:30 ET session window before feature building.
Reason: training (ml/train_time_split.py:245-247) slices each day to 9:00-16:30
before computing features; serving previously fed premarket/after-hours bars into
build_v6_features, skewing first_hour_return, range/position features,
bullish_bar_ratio, and gap_filled.
Revisit: stable unless models are retrained with a different session window.
"""

import pytest
import pandas as pd

from server.v6.predictions import filter_session_bars, get_v6_prediction
from server.v6.features import build_v6_features
from server.models.store import intraday_v6_models

NY = 'America/New_York'
DAY = '2026-01-20'  # Tuesday

# The features the session filter must protect (per work order R2)
FILTER_SENSITIVE_FEATURES = [
    'first_hour_return', 'position_in_range', 'range_so_far_pct',
    'near_high', 'gap_filled', 'bullish_bar_ratio', 'last_hour_return',
]


def _ms(hour):
    """ms epoch for DAY at the given ET hour"""
    return int(pd.Timestamp(f'{DAY} {hour:02d}:00', tz=NY).value // 10**6)


def _bar(hour, o, h, l, c):
    return {'o': o, 'h': h, 'l': l, 'c': c, 'v': 100000, 't': _ms(hour)}


@pytest.fixture
def premarket_bars():
    """4-8 AM premarket bars: lower low (499.5, fills the gap), higher high
    (510.0), and a different bullish/bearish mix than the RTH bars."""
    return [
        _bar(4, 503.0, 503.5, 501.0, 501.8),   # bearish
        _bar(5, 501.8, 502.0, 499.5, 500.2),   # bearish, low 499.5 <= prev close 500
        _bar(6, 500.2, 501.5, 500.0, 501.0),   # bullish
        _bar(7, 501.0, 510.0, 500.8, 509.0),   # bullish, high 510.0
        _bar(8, 509.0, 509.5, 505.5, 505.9),   # bearish
    ]


@pytest.fixture
def rth_bars():
    """Regular-session bars, hours 9-13 (the training 9:00-16:30 slice)"""
    return [
        _bar(9, 505.8, 507.2, 504.9, 506.6),
        _bar(10, 506.6, 508.0, 506.1, 507.5),
        _bar(11, 507.5, 508.4, 506.8, 507.1),
        _bar(12, 507.1, 507.8, 505.6, 506.0),
        _bar(13, 506.0, 507.0, 505.2, 506.9),
    ]


@pytest.fixture
def daily_bars():
    """8 daily bars (>= 7 required); today gaps up 506 vs prev close 500"""
    return [
        {'o': 488.0, 'h': 492.0, 'l': 486.0, 'c': 490.0, 'v': 1e6, 't': 0},
        {'o': 490.0, 'h': 494.0, 'l': 489.0, 'c': 493.0, 'v': 1e6, 't': 1},
        {'o': 493.0, 'h': 497.0, 'l': 491.0, 'c': 495.0, 'v': 1e6, 't': 2},
        {'o': 495.0, 'h': 498.0, 'l': 493.0, 'c': 496.0, 'v': 1e6, 't': 3},
        {'o': 496.0, 'h': 499.0, 'l': 494.0, 'c': 497.0, 'v': 1e6, 't': 4},
        {'o': 497.0, 'h': 500.0, 'l': 495.0, 'c': 498.0, 'v': 1e6, 't': 5},
        {'o': 498.0, 'h': 501.0, 'l': 496.0, 'c': 500.0, 'v': 1e6, 't': 6},  # yesterday
        {'o': 506.0, 'h': 508.0, 'l': 504.0, 'c': 505.0, 'v': 1e6, 't': 7},  # today
    ]


class TestSessionFilter:
    """R2: serving filters hourly bars to training's 9:00-16:30 window"""

    def test_filter_drops_premarket_keeps_rth(self, premarket_bars, rth_bars):
        filtered = filter_session_bars(premarket_bars + rth_bars)
        assert [b['t'] for b in filtered] == [b['t'] for b in rth_bars]

    def test_filter_keeps_hours_9_through_16(self):
        bars = [_bar(h, 500.0, 501.0, 499.0, 500.5) for h in range(0, 24)]
        kept_hours = [
            pd.Timestamp(b['t'], unit='ms', tz=NY).hour
            for b in filter_session_bars(bars)
        ]
        assert kept_hours == list(range(9, 17))  # 9..16 inclusive, NOT 9:30-tight

    def test_features_match_session_subset_alone(self, premarket_bars, rth_bars, daily_bars):
        """Features built after the serving filter must equal the values computed
        from the 9:00-16:30 subset alone (training's slice)."""
        today_open = daily_bars[-1]['o']

        served, _ = build_v6_features(
            filter_session_bars(premarket_bars + rth_bars),
            daily_bars, today_open, current_hour=13,
        )
        from_subset, _ = build_v6_features(
            rth_bars, daily_bars, today_open, current_hour=13,
        )

        for name in FILTER_SENSITIVE_FEATURES:
            assert served[name] == pytest.approx(from_subset[name], abs=1e-12), (
                f"{name}: served {served[name]} != session-subset {from_subset[name]}"
            )

    def test_unfiltered_premarket_bars_would_skew_features(self, premarket_bars, rth_bars, daily_bars):
        """Sanity: without the filter these features WOULD diverge — proves the
        filter is load-bearing, not vacuous."""
        today_open = daily_bars[-1]['o']
        unfiltered, _ = build_v6_features(
            premarket_bars + rth_bars, daily_bars, today_open, current_hour=13,
        )
        clean, _ = build_v6_features(rth_bars, daily_bars, today_open, current_hour=13)

        assert unfiltered['first_hour_return'] != pytest.approx(clean['first_hour_return'])
        assert unfiltered['bullish_bar_ratio'] != pytest.approx(clean['bullish_bar_ratio'])
        assert unfiltered['range_so_far_pct'] != pytest.approx(clean['range_so_far_pct'])
        assert unfiltered['position_in_range'] != pytest.approx(clean['position_in_range'])
        assert unfiltered['gap_filled'] == 1 and clean['gap_filled'] == 0

    def test_empty_after_filter_returns_no_trade_tuple(self, premarket_bars, daily_bars):
        """Premarket-only data must yield (None, None, None, None) so callers emit
        NO_TRADE via the existing 'V6 model unavailable' path (signals.py)."""
        intraday_v6_models['_TEST_'] = {'feature_cols': []}
        try:
            result = get_v6_prediction('_test_', premarket_bars, daily_bars, 9)
            assert result == (None, None, None, None)
        finally:
            intraday_v6_models.pop('_TEST_', None)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
