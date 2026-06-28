"""
EXPERIMENT — Tradeable-aligned intraday V6 variant.

# [ml-engineer 2026-06-19] Experimental intraday head: target = sign(close - price_10am),
#   decision at the 10:00 ET bar, features ≤10:00 (reuses EARLY head's exact feature builder).
# Reason: the deployed EARLY head predicts Target A (close > daily OPEN) decided at 10am, but
#   the strategy can only TRADE at 10am, so the open→10am move is uncapturable. Scored on the
#   tradeable outcome (close vs the 10:00 price) it wins ~74% on high-conf days. Hypothesis:
#   training ON the tradeable-aligned target may predict the captured move better. This is a
#   bounded staging experiment — SEPARATE pickles, NO promotion, NO serving/live writes.
# Revisit: discard after the comparison is recorded; do NOT wire into ml/v6_models/.

DO NOT PROMOTE. DO NOT OVERWRITE ml/v6_models/ OR the production early/late heads.

What this does, leak-free:
  - target = 1 if (daily close > price at 10:00 ET) else 0
  - decision/feature snapshot at the 10:00 ET bar (bars_so_far = 9:00 + 10:00 bars)
  - features come from train_time_split.create_features (the EARLY head's exact set);
    price_11am is forced None at hour 10, so current_vs_11am / above_11am = 0 (no post-10am info)
  - chronological split from config.py: train 2000-01-01..2025-12-31, test 2026-01-01..2026-06-10
  - OOF train-only ensemble weights (the de-leaked train_ensemble), scaler fit on train only
  - saves ml/models/{tk}_intraday_v6_aligned.pkl  (staging only)
  - dumps per-day OOS preds to ml/experiments/.cache/v6_preds_aligned.parquet
"""

import os
import sys
import pickle
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.preprocessing import RobustScaler
from sklearn.metrics import accuracy_score

# Run from ml/ so `import config` / `import train_time_split` resolve.
ML_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

from config import TRAIN_START, TRAIN_END, TEST_START, TEST_END  # noqa: E402
import train_time_split as tts  # noqa: E402

MODELS_DIR = os.path.join(ML_DIR, 'models')
CACHE_DIR = os.path.join(ML_DIR, 'experiments', '.cache')
os.makedirs(CACHE_DIR, exist_ok=True)
PRED_PARQUET = os.path.join(CACHE_DIR, 'v6_preds_aligned.parquet')

TICKERS = ['SPY', 'QQQ', 'IWM']
DECISION_HOUR = 10  # 10:00 ET bar


def build_aligned_samples(ticker, daily_df, hourly_df, start_date, end_date):
    """One sample per trading day, snapshot at the 10:00 ET bar.

    Returns a DataFrame with the EARLY head's feature columns plus:
      - target_aligned : 1 if today_close > price_10am else 0   (the new tradeable target)
      - target_bullish : 1 if today_close > today_open else 0    (close-vs-open, for reference)
      - day            : trading date (for the per-day OOS dump)
      - price_10am     : the 10:00 ET price (decision-time price)
    Rows where the 10:00 bar or price is missing are dropped (cannot trade/label them).
    """
    start = pd.to_datetime(start_date).date()
    end = pd.to_datetime(end_date).date()

    rows = []
    trading_days = sorted(set(hourly_df.index.date))

    for day in trading_days:
        if day < start or day > end:
            continue
        if day not in daily_df.index:
            continue

        daily_dates = list(daily_df.index)
        day_idx = daily_dates.index(day)
        if day_idx < 10:
            continue

        today = daily_df.loc[day]
        prev_day = daily_df.iloc[day_idx - 1]
        prev_prev_day = daily_df.iloc[day_idx - 2]

        today_open = today['Open']
        today_close = today['Close']

        # Decision-time price = close of the 10:00 ET bar (known at 10:00).
        price_10am = tts.get_price_at_hour(hourly_df, day, DECISION_HOUR)
        if price_10am is None or not np.isfinite(price_10am) or price_10am <= 0:
            continue

        # Tradeable-aligned target: did the LAST 6 hours (10am -> close) go up?
        target_aligned = 1 if today_close > price_10am else 0
        # Reference: close-vs-open (the deployed EARLY head's label).
        target_bullish = 1 if today_close > today_open else 0

        # Session bars exactly as training slices them (9:00-16:30 ET).
        day_start = pd.Timestamp(day).tz_localize('America/New_York').replace(hour=9, minute=0)
        day_end = pd.Timestamp(day).tz_localize('America/New_York').replace(hour=16, minute=30)
        day_bars = hourly_df[(hourly_df.index >= day_start) & (hourly_df.index <= day_end)]
        if len(day_bars) < 2:
            continue

        # bars_so_far = every session bar up to and including the 10:00 bar.
        mask_le_10 = day_bars.index.hour <= DECISION_HOUR
        bars_so_far = day_bars[mask_le_10]
        if len(bars_so_far) < 1:
            continue
        # Confirm the snapshot bar is the 10:00 bar (hour == 10), i.e. we actually have it.
        if bars_so_far.iloc[-1].name.hour != DECISION_HOUR:
            # No clean 10:00 bar (e.g. only a 9:00 bar present). Skip — cannot decide at 10am.
            continue

        # price_11am MUST be None at hour 10 — forbids any post-10am feature info.
        features = tts.create_features(
            bars_so_far, today_open, prev_day, prev_prev_day, daily_df, day_idx, price_11am=None
        )
        features['target_aligned'] = target_aligned
        features['target_bullish'] = target_bullish
        features['day'] = day
        features['price_10am'] = price_10am
        rows.append(features)

    return pd.DataFrame(rows)


def wilson_ci(k, n, z=1.96):
    """Wilson 95% CI for a binomial proportion (k successes of n)."""
    if n == 0:
        return (float('nan'), float('nan'))
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def main():
    print("=" * 72)
    print("  EXPERIMENT: tradeable-aligned intraday V6 (target = close > price_10am)")
    print("  STAGING ONLY — no promotion, no serving/live writes")
    print("=" * 72)
    print(f"  Train: {TRAIN_START} .. {TRAIN_END}")
    print(f"  Test:  {TEST_START} .. {TEST_END}")
    print(f"  Decision/feature snapshot: {DECISION_HOUR}:00 ET bar")
    print()

    all_pred_rows = []
    summary = {}

    for ticker in TICKERS:
        print(f"\n{'='*72}\n  {ticker}\n{'='*72}")
        daily_df = tts.fetch_daily_data(ticker, TRAIN_START, TEST_END)
        hourly_df = tts.fetch_hourly_data(ticker, TRAIN_START, TEST_END)

        print("  Building aligned samples (one per day @ 10:00 ET)...")
        train_df = build_aligned_samples(ticker, daily_df, hourly_df, TRAIN_START, TRAIN_END)
        test_df = build_aligned_samples(ticker, daily_df, hourly_df, TEST_START, TEST_END)
        print(f"    Train days: {len(train_df)}   Test days: {len(test_df)}")

        meta_cols = ['target_aligned', 'target_bullish', 'day', 'price_10am']
        feature_cols = [c for c in train_df.columns if c not in meta_cols]
        # Lock feature order to the production EARLY head's feature_cols for parity sanity.
        print(f"    n features: {len(feature_cols)}")

        X_train = train_df[feature_cols].replace([np.inf, -np.inf], 0).fillna(0)
        y_train = train_df['target_aligned'].astype(int)
        X_test = test_df[feature_cols].replace([np.inf, -np.inf], 0).fillna(0)
        y_test = test_df['target_aligned'].astype(int)

        # Train-class balance (the cost-of-being-wrong context).
        tr_pos = float(y_train.mean()) if len(y_train) else float('nan')
        te_pos = float(y_test.mean()) if len(y_test) else float('nan')
        print(f"    Train P(close>10am)={tr_pos:.3f}   Test P(close>10am)={te_pos:.3f}")

        # Scaler fit on TRAIN only (preprocessing honesty).
        scaler = RobustScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s = scaler.transform(X_test)

        # De-leaked ensemble: OOF train-only member weights; holdout only for reporting.
        models, weights, ens_acc = tts.train_ensemble(
            X_train_s, y_train, X_test_s, y_test, f"{ticker} aligned"
        )

        # OOS probabilities (weighted ensemble) on the holdout.
        prob = np.zeros(len(y_test))
        for n, m in models.items():
            prob += m.predict_proba(X_test_s)[:, 1] * weights[n]

        pred_dir = np.where(prob >= 0.5, 1, -1)
        label = y_test.to_numpy().astype(int)
        highconf = (prob >= 0.75) | (prob <= 0.25)

        # Overall OOS accuracy (argmax 0.5).
        overall_acc = accuracy_score(label, (prob >= 0.5).astype(int))
        ov_lo, ov_hi = wilson_ci(int(((prob >= 0.5).astype(int) == label).sum()), len(label))

        # High-confidence bucket accuracy on the close-vs-10am outcome.
        hc_n = int(highconf.sum())
        if hc_n > 0:
            hc_pred = (prob[highconf] >= 0.5).astype(int)
            hc_label = label[highconf]
            hc_correct = int((hc_pred == hc_label).sum())
            hc_acc = hc_correct / hc_n
            hc_lo, hc_hi = wilson_ci(hc_correct, hc_n)
            # direction split of the high-conf calls
            hc_long = int((prob[highconf] >= 0.75).sum())
            hc_short = int((prob[highconf] <= 0.25).sum())
        else:
            hc_acc = float('nan'); hc_lo = hc_hi = float('nan'); hc_correct = 0
            hc_long = hc_short = 0

        print(f"\n  {ticker} OOS:")
        print(f"    Overall acc:    {overall_acc:.3f}  (n={len(label)}, 95% CI [{ov_lo:.3f},{ov_hi:.3f}])")
        print(f"    High-conf acc:  {hc_acc:.3f}  (n={hc_n}, correct={hc_correct}, 95% CI [{hc_lo:.3f},{hc_hi:.3f}])")
        print(f"    High-conf dir:  LONG(>=.75)={hc_long}  SHORT(<=.25)={hc_short}")

        summary[ticker] = {
            'train_days': int(len(train_df)),
            'test_days': int(len(test_df)),
            'train_pos_rate': tr_pos,
            'test_pos_rate': te_pos,
            'overall_acc': float(overall_acc),
            'overall_ci': [float(ov_lo), float(ov_hi)],
            'highconf_n': hc_n,
            'highconf_acc': float(hc_acc) if hc_n else None,
            'highconf_ci': [float(hc_lo), float(hc_hi)] if hc_n else None,
            'highconf_long': hc_long,
            'highconf_short': hc_short,
            'ensemble_weights': {k: float(v) for k, v in weights.items()},
        }

        # Per-day prediction dump rows.
        for i in range(len(test_df)):
            all_pred_rows.append({
                'ticker': ticker,
                'day': pd.to_datetime(test_df['day'].iloc[i]).strftime('%Y-%m-%d'),
                'prob': float(prob[i]),
                'pred_dir': int(pred_dir[i]),
                'label': int(label[i]),
                'highconf': bool(highconf[i]),
            })

        # Save SEPARATE experimental pickle (staging only).
        model_data = {
            'ticker': ticker,
            'version': 'v6_intraday_aligned_EXPERIMENT',
            'experiment': True,
            'do_not_promote': True,
            'target': 'sign(daily_close - price_at_10:00_ET)',
            'decision_hour_et': DECISION_HOUR,
            'trained_at': datetime.now().isoformat(),
            'train_period': [TRAIN_START, TRAIN_END],
            'test_period': [TEST_START, TEST_END],
            'feature_cols': feature_cols,
            'scaler_aligned': scaler,
            'models_aligned': models,
            'weights_aligned': weights,
            'oos_overall_acc': float(overall_acc),
            'oos_highconf_acc': float(hc_acc) if hc_n else None,
            'oos_highconf_n': hc_n,
        }
        out_path = os.path.join(MODELS_DIR, f'{ticker.lower()}_intraday_v6_aligned.pkl')
        with open(out_path, 'wb') as f:
            pickle.dump(model_data, f)
        print(f"    saved -> {out_path}")

    # Write per-day OOS predictions parquet (exact columns required).
    preds = pd.DataFrame(all_pred_rows, columns=['ticker', 'day', 'prob', 'pred_dir', 'label', 'highconf'])
    preds.to_parquet(PRED_PARQUET, index=False)
    print(f"\n  Per-day OOS preds -> {PRED_PARQUET}  ({len(preds)} rows)")

    # Final comparison table.
    print("\n" + "=" * 72)
    print("  SUMMARY — tradeable-aligned target (close vs 10:00 ET)")
    print("=" * 72)
    print(f"  {'Ticker':<7}{'HC acc':>9}{'HC n':>7}{'HC CI95':>20}{'Overall':>9}{'Trn P+':>8}{'Tst P+':>8}")
    for tk, s in summary.items():
        ci = s['highconf_ci']
        ci_s = f"[{ci[0]:.2f},{ci[1]:.2f}]" if ci else "n/a"
        hc = f"{s['highconf_acc']:.3f}" if s['highconf_acc'] is not None else "n/a"
        print(f"  {tk:<7}{hc:>9}{s['highconf_n']:>7}{ci_s:>20}{s['overall_acc']:>9.3f}"
              f"{s['train_pos_rate']:>8.3f}{s['test_pos_rate']:>8.3f}")

    import json
    print("\nJSON_SUMMARY_START")
    print(json.dumps(summary, indent=2))
    print("JSON_SUMMARY_END")


if __name__ == '__main__':
    main()
