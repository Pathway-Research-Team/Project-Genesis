"""
V6 Feature Engineering

Builds the 29 features required by V6 time-split model.
MUST match train_time_split.py exactly.

# [ml-engineer 2026-06-14] EXPERIMENT (branch experiment/intraday-v7-4features):
# optional peer/VIXY context adds 5 V7-candidate columns (range_expansion,
# peer_gap_mean, peer_current_vs_open_mean, vix_proxy_relative, vixy_gap). When
# the context kwargs are absent (current production callers) the new columns are
# emitted at their NEUTRAL DEFAULTS so the 29-feature production models still load
# and the gate's key-set parity check still passes. The experiment gate supplies
# real peer/VIXY bars so the serving formula is exercised honestly.
# Reason: validate-or-kill cross-asset/vol-regime features through the real
#         serving feature path without forking the formula (parity by construction).
# Revisit: KILL -> revert this file; GO -> wire peer/VIXY fetch into the intraday
#          serving route + make the columns mandatory.
"""

import pandas as pd
import numpy as np

# Neutral defaults emitted when the experiment's peer/VIXY context is unavailable.
# These are the "no information" values: a ratio of 1.0 (= at its own mean / no
# expansion) and a delta of 0.0 (= no peer move / no vix gap).
V7_NEUTRAL_DEFAULTS = {
    'range_expansion': 1.0,
    'peer_gap_mean': 0.0,
    'peer_current_vs_open_mean': 0.0,
    'vix_proxy_relative': 1.0,
    'vixy_gap': 0.0,
}


def _v7_peer_gap_mean(peer_daily: dict) -> float:
    """Mean of peers' overnight gap = (peer_today_open - peer_prev_close)/peer_prev_close.

    LEAK-FREE: peer today open is the 9:30 regular-market open (known at decision
    time); peer prev close is a completed prior daily bar. No today peer h/l/c,
    no future bars.
    peer_daily[symbol] = list of that peer's daily bar dicts, today's bar last
    (today bar carries only a trustworthy open).
    """
    gaps = []
    for bars in (peer_daily or {}).values():
        if not bars or len(bars) < 2:
            continue
        today_o = bars[-1]['o']
        prev_c = bars[-2]['c']
        if prev_c:
            gaps.append((today_o - prev_c) / prev_c)
    return float(np.mean(gaps)) if gaps else V7_NEUTRAL_DEFAULTS['peer_gap_mean']


def _v7_peer_current_vs_open_mean(peer_current: dict) -> float:
    """Mean of peers' intraday drive = (peer_current_close - peer_today_open)/peer_today_open.

    LEAK-FREE: peer current close is the peer's last hourly bar AT THE SAME
    DECISION HOUR (known now); peer today open is the 9:30 open. No future bars.
    peer_current[symbol] = (peer_today_open, peer_current_close).
    """
    vals = []
    for v in (peer_current or {}).values():
        if not v:
            continue
        peer_open, peer_close = v
        if peer_open:
            vals.append((peer_close - peer_open) / peer_open)
    return float(np.mean(vals)) if vals else V7_NEUTRAL_DEFAULTS['peer_current_vs_open_mean']


def _v7_vix_features(vixy_daily: list) -> tuple:
    """(vix_proxy_relative, vixy_gap) from VIXY daily bars.

    vix_proxy_relative = VIXY_prev_close / mean(VIXY prev 20 closes)
    vixy_gap           = (VIXY_today_open - VIXY_prev_close) / VIXY_prev_close

    LEAK-FREE: prev_close + the 20 closes before it are completed daily bars;
    VIXY today open is the 9:30 open. Today's VIXY h/l/c are never read.
    vixy_daily = list of VIXY daily bar dicts, today's bar last (only its open used).
    Returns the neutral defaults when VIXY history is unavailable (e.g. pre-2011
    training rows — VIXY inception 2011-01-04).
    """
    if not vixy_daily or len(vixy_daily) < 22:
        return (V7_NEUTRAL_DEFAULTS['vix_proxy_relative'],
                V7_NEUTRAL_DEFAULTS['vixy_gap'])
    today_o = vixy_daily[-1]['o']
    prev_c = vixy_daily[-2]['c']
    prev_20 = [b['c'] for b in vixy_daily[-22:-2]]  # 20 closes ending the day before yesterday
    mean_20 = float(np.mean(prev_20)) if prev_20 else 0.0
    rel = (prev_c / mean_20) if mean_20 else V7_NEUTRAL_DEFAULTS['vix_proxy_relative']
    gap = ((today_o - prev_c) / prev_c) if prev_c else V7_NEUTRAL_DEFAULTS['vixy_gap']
    return (float(rel), float(gap))


def build_v6_features(
    hourly_bars: list,
    daily_bars: list,
    today_open: float,
    current_hour: int,
    peer_daily: dict = None,
    peer_current: dict = None,
    vixy_daily: list = None,
) -> dict:
    """Build V6 model features from market data

    Args:
        hourly_bars: List of hourly bar dicts with o, h, l, c, v, t
        daily_bars: List of daily bar dicts with o, h, l, c, v, t
        today_open: Today's open price (from daily bar, NOT hourly)
        current_hour: Current hour in ET
        peer_daily: EXPERIMENT — {peer_symbol: [daily bars]} for peer_gap_mean
            and range-context; today's peer bar last (open only). Optional.
        peer_current: EXPERIMENT — {peer_symbol: (peer_today_open, peer_close_now)}
            at the SAME decision hour, for peer_current_vs_open_mean. Optional.
        vixy_daily: EXPERIMENT — VIXY daily bars (today last, open only) for
            vix_proxy_relative + vixy_gap. Optional.

    Returns:
        Dict of feature values matching V6 model feature_cols
    """
    # [backend 2026-06-12] Parity fixes: daily-bar minimum raised 3 -> 7; streaks and
    # volatility_5d no longer read daily_bars[-1] (today = the label on historical days);
    # mean_reversion_signal restored to training's -prev_body formula.
    # Reason: serving must mirror ml/train_time_split.py:104-131 exactly — the deployed
    # scalers/models were fit on those definitions, and reading today's daily bar leaked
    # the label into replay/backfill predictions.
    # Revisit: stable; re-derive from train_time_split.py if features are ever retrained.
    if len(hourly_bars) < 1 or len(daily_bars) < 7:
        return None

    current_close = hourly_bars[-1]['c']
    current_high = max(b['h'] for b in hourly_bars)
    current_low = min(b['l'] for b in hourly_bars)

    # Previous days (daily_bars[-1] is today: only its open is known at prediction time)
    prev_day = daily_bars[-2]
    prev_prev_day = daily_bars[-3]

    # Get 11 AM price if available
    price_11am = None
    for bar in hourly_bars:
        bar_hour = pd.Timestamp(bar['t'], unit='ms', tz='America/New_York').hour
        if bar_hour == 11:
            price_11am = bar['c']
            break

    # Core calculations
    gap = (today_open - prev_day['c']) / prev_day['c']
    range_so_far = max(current_high - current_low, 0.0001)

    # Calculate time_pct like training: (hours since 9 AM) / 6.5
    last_bar_time = pd.Timestamp(hourly_bars[-1]['t'], unit='ms', tz='America/New_York')
    hours_since_open = (last_bar_time.hour - 9) + (last_bar_time.minute / 60)
    time_pct = min(max(hours_since_open / 6.5, 0), 1)

    features = {
        # Core features
        'gap': gap,
        'gap_size': abs(gap),
        'gap_direction': 1 if gap > 0 else (-1 if gap < 0 else 0),

        # Previous day features
        'prev_return': (prev_day['c'] - prev_prev_day['c']) / prev_prev_day['c'],
        'prev_range': (prev_day['h'] - prev_day['l']) / prev_day['c'],
        'prev_body': (prev_day['c'] - prev_day['o']) / prev_day['o'],
        'prev_bullish': 1 if prev_day['c'] > prev_day['o'] else 0,

        # Current position features
        'current_vs_open': (current_close - today_open) / today_open,
        'current_vs_open_direction': 1 if current_close > today_open else (-1 if current_close < today_open else 0),
        'above_open': 1 if current_close > today_open else 0,
        'position_in_range': (current_close - current_low) / range_so_far,
        'range_so_far_pct': range_so_far / today_open,

        # Near high - match training: (high - current) < (current - low)
        'near_high': 1 if (current_high - current_close) < (current_close - current_low) else 0,

        # Gap status
        'gap_filled': 1 if (gap > 0 and current_low <= prev_day['c']) or (gap <= 0 and current_high >= prev_day['c']) else 0,
        'morning_reversal': 1 if (gap > 0 and current_close < today_open) or (gap < 0 and current_close > today_open) else 0,

        # Time and momentum
        'time_pct': time_pct,
        'first_hour_return': (hourly_bars[0]['c'] - today_open) / today_open if len(hourly_bars) >= 1 else 0,
        'last_hour_return': (hourly_bars[-1]['c'] - hourly_bars[-2]['c']) / hourly_bars[-2]['c'] if len(hourly_bars) >= 2 else 0,
        'bullish_bar_ratio': sum(1 for b in hourly_bars if b['c'] > b['o']) / len(hourly_bars) if hourly_bars else 0.5,

        # Day of week
        'is_monday': 1 if last_bar_time.dayofweek == 0 else 0,
        'is_friday': 1 if last_bar_time.dayofweek == 4 else 0,

        # Mean reversion signal — training definition (train_time_split.py:113-114):
        # negative of yesterday's body return, NOT a gap-threshold bucket.
        'mean_reversion_signal': -((prev_day['c'] - prev_day['o']) / prev_day['o']),
    }

    # 11 AM features
    if price_11am is not None and current_hour >= 11:
        features['current_vs_11am'] = (current_close - price_11am) / price_11am
        features['above_11am'] = 1 if current_close > price_11am else 0
    else:
        features['current_vs_11am'] = 0
        features['above_11am'] = 0

    # Multi-day features
    if len(daily_bars) >= 7:
        features['return_3d'] = (daily_bars[-2]['c'] - daily_bars[-5]['c']) / daily_bars[-5]['c']
        features['return_5d'] = (daily_bars[-2]['c'] - daily_bars[-7]['c']) / daily_bars[-7]['c']
        # Five daily returns ending at YESTERDAY's close (train_time_split.py:104-110).
        # Must NOT include today's bar (daily_bars[-1]) — its close is the label.
        returns = [(daily_bars[i]['c'] - daily_bars[i-1]['c']) / daily_bars[i-1]['c'] for i in range(-6, -1)]
        features['volatility_5d'] = np.std(returns) if len(returns) >= 3 else 0
    else:
        features['return_3d'] = 0
        features['return_5d'] = 0
        features['volatility_5d'] = 0

    # Consecutive days — mirror train_time_split.py:116-131: start at YESTERDAY
    # (daily_bars[-2], never today's still-forming bar), walk back up to 5 bars,
    # with direction guards; doji bars (c == o) are skipped, not streak-breaking.
    consecutive_up = 0
    consecutive_down = 0
    for i in range(2, min(7, len(daily_bars) + 1)):
        bar = daily_bars[-i]
        if bar['c'] > bar['o']:
            if consecutive_down == 0:
                consecutive_up += 1
            else:
                break
        elif bar['c'] < bar['o']:
            if consecutive_up == 0:
                consecutive_down += 1
            else:
                break
    features['consecutive_up'] = consecutive_up
    features['consecutive_down'] = consecutive_down

    # ---------------------------------------------------------------------
    # [ml-engineer 2026-06-14] EXPERIMENT V7 features (5 columns).
    # Each formula below is IDENTICAL to ml/train_time_split.py:create_features
    # (parity by construction). When context is absent -> neutral defaults.
    # ---------------------------------------------------------------------

    # (B1) range_expansion = today's range-so-far / mean(prev 5 daily ranges).
    # LEAK-FREE: range_so_far is from bars seen so far today; the 5 daily ranges
    # are completed prior bars (daily_bars[-6:-1], excludes today daily_bars[-1]).
    if len(daily_bars) >= 6:
        prev5_ranges = [(daily_bars[i]['h'] - daily_bars[i]['l']) for i in range(-6, -1)]
        mean_prev5_range = float(np.mean(prev5_ranges)) if prev5_ranges else 0.0
        features['range_expansion'] = (range_so_far / mean_prev5_range
                                       if mean_prev5_range > 0
                                       else V7_NEUTRAL_DEFAULTS['range_expansion'])
    else:
        features['range_expansion'] = V7_NEUTRAL_DEFAULTS['range_expansion']

    # (A1) peer_gap_mean, (A2) peer_current_vs_open_mean, (A5) vix features.
    features['peer_gap_mean'] = _v7_peer_gap_mean(peer_daily)
    features['peer_current_vs_open_mean'] = _v7_peer_current_vs_open_mean(peer_current)
    vix_rel, vixy_gap = _v7_vix_features(vixy_daily)
    features['vix_proxy_relative'] = vix_rel
    features['vixy_gap'] = vixy_gap

    return features, price_11am
