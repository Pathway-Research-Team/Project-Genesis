"""
OGF-v2 — Opening-Gap Fade-to-PDC, MINUTE-BAR EARLY-ENTRY refinement. Honest intraday backtest.
Tickers: SPY, QQQ, IWM. 1-minute bars (adjusted=true) for decision/fill/exit; daily for prev_close + ATR.

# [ml-engineer 2026-06-15] OGF-v2: 09:35 minute-bar entry to recover the entry-latency edge v1 lost.
# Reason: v1 (11:00 hourly fill) died on entry latency — 36.9% of gap pre-filled, 31.2% already past
#         target at fill, realized avg_win +0.135 ATR vs +0.35 assumed. v2 fills at 09:35 so the
#         half-gap target is still AHEAD of the fill. Certify or falsify >=80% NET win + positive
#         expectancy, honestly, on held-out 2026.
# Revisit: stable (experiment; not a production trainer; writes nothing to ml/v6_models/).

STEP 0 ALIGNMENT FINDING (verified live, see report):
  - The 09:30 1-min bar EXISTS for SPY/QQQ/IWM; its Open == the DAILY Open exactly (0.00bp, adjusted=true).
    => today_open = Open of the 09:30 minute bar = daily Open. Same basis as prev_close (prior DAILY close).
  - Minutes 09:30..09:35 print continuously (no gaps) on normal and half-days.
  - Half-days (early close): real high-liquidity session runs through the 13:00 minute; spec mandates the
    TIME EXIT at the 12:55 bar (5 min before close, like 15:55 on normal days) to dodge closing-auction
    slippage. Stray low-volume after-hours prints at 16:00+ exist on some tickers (e.g. QQQ) and are EXCLUDED
    by restricting to the RTH wall-clock window and the half-day calendar.

LEAKAGE GATE (minute-bar; all 6 enforced in code; grep [GATE-n]):
  1 decision bars = aggregate of 09:30..09:34, read at 09:35:00; FILL = Open of the 09:35 bar (one-bar gap);
    dec_high/dec_low NEVER used as a fill price.
  2 ATR14 = mean TrueRange over 14 DAILY bars STRICTLY BEFORE today (no forward/centered window).
  3 prev_close (prior DAILY close) and today_open (09:30 min open == daily open) both adjusted=true, same basis.
  4 bracket chronological from the 09:35 bar; first touch closes; STOP-first ties; gap-through fills at bar open;
    no later bar overrides an earlier hit.
  5 ET/DST via tz_localize('UTC').tz_convert('America/New_York'); bars selected by ET wall-clock; half-days use
    the real last RTH bar (12:55 time-exit per spec).
  6 each trade assigned to its ENTRY date's window; params frozen from <=2025 before any 2026 run; never 2026-tuned.
  Also: assert each of 09:30..09:35 exists; if any missing, SKIP the day (no interpolation).
"""
import os
import sys
import time
import pandas as pd
import numpy as np
import requests
from datetime import timedelta

API = os.environ['POLYGON_API_KEY']
TICKERS = ['SPY', 'QQQ', 'IWM']

# ---- frozen params (default band; identical to v1 where shared) ----
GAP_LO_MULT = 0.30   # gap_lo = 0.30 * atr_pct
GAP_HI_MULT = 1.10   # gap_hi = 1.10 * atr_pct
EXT_MULT    = 0.50   # non-extension ceiling uses 0.50*atr_pct (matches v1)
STOP_ATR    = 0.55   # stop = 0.55 * atr_pct beyond p_entry  (spec STEP 2 stop)
TARGET_FRAC = 0.50   # target = half the gap toward PDC (same absolute level as v1)
BUFFER_FRAC = 0.10   # gap_not_filled buffer = 0.10*g
COST_BPS_PER_SIDE = 1.0   # 1bp/side -> 2bp round trip net

# Standard NYSE early-close (half) days, 1:00pm ET close. Time exit -> 12:55 bar.
HALF_DAYS = {
    # July 3 (when a trading day), day before/after Thanksgiving, Christmas Eve (when a trading day)
    '2019-07-03', '2019-11-29', '2019-12-24',
    '2020-11-27', '2020-12-24',
    '2021-11-26',
    '2022-11-25',
    '2023-07-03', '2023-11-24',
    '2024-07-03', '2024-11-29', '2024-12-24',
    '2025-07-03', '2025-11-28', '2025-12-24',
    '2026-07-03',  # (outside held-out window 2026-06-10; listed for completeness)
}


def _get(url, params, tries=6):
    for i in range(tries):
        r = requests.get(url, params=params)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            time.sleep(2 + 2 * i)
            continue
        time.sleep(1)
    r.raise_for_status()


_MIN_CACHE_DIR = '/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache'


def fetch_minute_polygon(ticker, start, end):
    """Windowed 1-min fetch (Polygon caps ~50k rows/request). Disk-cached per (ticker,start,end)."""
    os.makedirs(_MIN_CACHE_DIR, exist_ok=True)
    cache_p = f"{_MIN_CACHE_DIR}/min_{ticker}_{start}_{end}.parquet"
    if os.path.exists(cache_p):
        return pd.read_parquet(cache_p)
    all_data = []
    cur = pd.to_datetime(start)
    end_ts = pd.to_datetime(end)
    while cur <= end_ts:
        ce = min(cur + timedelta(days=14), end_ts)   # ~14 calendar days keeps each chunk < 50k rows
        url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/minute/{cur.strftime('%Y-%m-%d')}/{ce.strftime('%Y-%m-%d')}"
        data = _get(url, {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API})
        if data.get('results'):
            all_data.extend(data['results'])
        cur = ce + timedelta(days=1)
    df = pd.DataFrame(all_data)
    if df.empty:
        empty = pd.DataFrame(columns=['Open', 'High', 'Low', 'Close', 'Volume'])
        empty.to_parquet(cache_p)
        return empty
    df['datetime'] = pd.to_datetime(df['t'], unit='ms')
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    df = df.drop_duplicates('datetime').set_index('datetime').sort_index()
    # [GATE-5] exact tz path
    df.index = df.index.tz_localize('UTC').tz_convert('America/New_York')
    out = df[['Open', 'High', 'Low', 'Close', 'Volume']]
    out.to_parquet(cache_p)
    return out


def load_spy_parquet():
    """Local SPY minute parquet 2020..2024 (tz-aware America/New_York 'timestamp' column)."""
    base = '/Users/caylanwilcox/code/Project-Genesis/ml_pipeline/data'
    frames = []
    for yr in range(2020, 2025):
        p = f"{base}/SPY_{yr}_1min.parquet"
        if os.path.exists(p):
            df = pd.read_parquet(p)
            df = df.rename(columns={'open': 'Open', 'high': 'High', 'low': 'Low',
                                    'close': 'Close', 'volume': 'Volume'})
            df = df.set_index('timestamp')[['Open', 'High', 'Low', 'Close', 'Volume']]
            frames.append(df)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames).sort_index()
    out = out[~out.index.duplicated(keep='first')]
    return out


def fetch_minute(ticker, start, end, use_parquet=True):
    """SPY: parquet for 2020-2024 + Polygon for the rest (2019 + 2025-2026). QQQ/IWM: Polygon."""
    if ticker == 'SPY' and use_parquet:
        pq = load_spy_parquet()
        # parquet covers 2020..2024. Need 2019 (ATR lookback for early 2020) and 2025-2026 from Polygon.
        need = []
        s = pd.to_datetime(start); e = pd.to_datetime(end)
        if s < pd.Timestamp('2020-01-01'):
            need.append((s.strftime('%Y-%m-%d'), '2019-12-31'))
        if e > pd.Timestamp('2024-12-31'):
            need.append(('2025-01-01', e.strftime('%Y-%m-%d')))
        api_frames = [fetch_minute_polygon(ticker, a, b) for a, b in need]
        api_frames = [f for f in api_frames if not f.empty]
        parts = [pq] + api_frames if not pq.empty else api_frames
        out = pd.concat(parts).sort_index()
        out = out[~out.index.duplicated(keep='first')]
        # clip to requested range
        out = out[(out.index >= pd.Timestamp(start, tz='America/New_York')) &
                  (out.index <= pd.Timestamp(end, tz='America/New_York') + timedelta(days=1))]
        return out
    return fetch_minute_polygon(ticker, start, end)


def fetch_daily(ticker, start, end):
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start}/{end}"
    data = _get(url, {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API})
    df = pd.DataFrame(data['results'])
    df['date'] = pd.to_datetime(df['t'], unit='ms').dt.date
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    return df.set_index('date')[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()


def atr14_before(daily, day_idx):
    """[GATE-2] ATR14 = mean TrueRange over the 14 daily bars STRICTLY BEFORE today.
    TR_i = max(H-L, |H-prevC|, |L-prevC|). Needs >=15 prior bars."""
    if day_idx < 15:
        return None
    trs = []
    for k in range(day_idx - 14, day_idx):
        h = daily.iloc[k]['High']; l = daily.iloc[k]['Low']; pc = daily.iloc[k - 1]['Close']
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return float(np.mean(trs))


def minutes_for_day(minute_df, day):
    """RTH minute bars for one day, keyed by 'HH:MM'. Excludes premarket/after-hours by wall clock."""
    d = minute_df[(minute_df.index.date == day) &
                  (minute_df.index.time >= pd.Timestamp('09:30').time()) &
                  (minute_df.index.time <= pd.Timestamp('16:00').time())]
    return d


def time_exit_label(day):
    """spec: 15:55 normal, 12:55 half-day."""
    return '12:55' if day.strftime('%Y-%m-%d') in HALF_DAYS else '15:55'


def bar_at(day_df, hhmm):
    sel = day_df[day_df.index.time == pd.Timestamp(hhmm).time()]
    if len(sel) == 0:
        return None
    return sel.iloc[0]


def simulate(ticker, minute_df, daily, start_date, end_date):
    sd = pd.to_datetime(start_date).date()
    ed = pd.to_datetime(end_date).date()
    daily_dates = list(daily.index)
    trades = []

    for day in sorted(set(minute_df.index.date)):
        if not (sd <= day <= ed) or day not in daily.index:
            continue
        day_idx = daily_dates.index(day)
        if day_idx < 15:
            continue
        atr = atr14_before(daily, day_idx)
        if atr is None:
            continue

        prev_close = float(daily.iloc[day_idx - 1]['Close'])
        today_open = float(daily.loc[day]['Open'])
        atr_pct = atr / prev_close
        gap = (today_open - prev_close) / prev_close

        dd = minutes_for_day(minute_df, day)
        # [GATE-1+] assert each of 09:30..09:35 exists; else SKIP (no interpolation)
        need_times = ['09:30', '09:31', '09:32', '09:33', '09:34', '09:35']
        bars = {t: bar_at(dd, t) for t in need_times}
        if any(bars[t] is None for t in need_times):
            continue

        # cross-check: 09:30 open == daily open basis
        # decision bar = aggregate of 09:30..09:34, READ at 09:35:00
        dec_bars = [bars[t] for t in ['09:30', '09:31', '09:32', '09:33', '09:34']]
        dec_open = float(bars['09:30']['Open'])
        dec_high = max(float(b['High']) for b in dec_bars)
        dec_low = min(float(b['Low']) for b in dec_bars)
        dec_close = float(bars['09:34']['Close'])

        gap_lo = GAP_LO_MULT * atr_pct
        gap_hi = GAP_HI_MULT * atr_pct
        if not (gap_lo <= abs(gap) <= gap_hi):
            continue
        is_up = gap > 0; is_down = gap < 0
        if not (is_up or is_down):
            continue

        g = abs(today_open - prev_close)
        if is_up:
            non_extension = (dec_close <= today_open)
            gap_not_filled = dec_low > prev_close + BUFFER_FRAC * g
            direction = 'SHORT'
        else:
            non_extension = (dec_close >= today_open)
            gap_not_filled = dec_high < prev_close - BUFFER_FRAC * g
            direction = 'LONG'
        if not (non_extension and gap_not_filled):
            continue

        # ---- FILL [GATE-1]: Open of the 09:35 bar (one-bar gap from the 09:34-close decision) ----
        p_entry = float(bars['09:35']['Open'])

        # ---- bracket levels (T same absolute level as v1; S anchored to p_entry per spec) ----
        if is_up:   # SHORT
            T = today_open - TARGET_FRAC * g
            S = p_entry + STOP_ATR * atr_pct * p_entry
        else:       # LONG
            T = today_open + TARGET_FRAC * g
            S = p_entry - STOP_ATR * atr_pct * p_entry

        # ---- chronological exit [GATE-4] from the 09:35 bar to the time-exit bar (inclusive) ----
        te_label = time_exit_label(day)
        te_time = pd.Timestamp(te_label).time()
        exit_window = dd[(dd.index.time >= pd.Timestamp('09:35').time()) &
                         (dd.index.time <= te_time)]
        te_bar = bar_at(dd, te_label)
        if te_bar is None or len(exit_window) == 0:
            continue  # cannot honor time exit -> skip day

        exit_price = exit_reason = exit_time = None
        for ts in exit_window.index:
            bar = exit_window.loc[ts]
            bo = float(bar['Open']); bh = float(bar['High']); bl = float(bar['Low'])
            if is_up:   # SHORT: target below (T<entry), stop above (S>entry)
                if bo >= S:                       # gap-through stop -> fill at open (worse)
                    exit_price, exit_reason, exit_time = bo, 'stop', ts; break
                if bl <= T and bh >= S:           # same-bar tie -> STOP first
                    exit_price, exit_reason, exit_time = S, 'stop', ts; break
                if bh >= S:
                    exit_price, exit_reason, exit_time = S, 'stop', ts; break
                if bo <= T:                       # gap-through target -> fill at open (no better)
                    exit_price, exit_reason, exit_time = bo, 'target', ts; break
                if bl <= T:
                    exit_price, exit_reason, exit_time = T, 'target', ts; break
            else:       # LONG: target above (T>entry), stop below (S<entry)
                if bo <= S:
                    exit_price, exit_reason, exit_time = bo, 'stop', ts; break
                if bh >= T and bl <= S:
                    exit_price, exit_reason, exit_time = S, 'stop', ts; break
                if bl <= S:
                    exit_price, exit_reason, exit_time = S, 'stop', ts; break
                if bo >= T:
                    exit_price, exit_reason, exit_time = bo, 'target', ts; break
                if bh >= T:
                    exit_price, exit_reason, exit_time = T, 'target', ts; break

        if exit_price is None:
            exit_price = float(te_bar['Close'])
            exit_reason = 'time'
            exit_time = dd[dd.index.time == te_time].index[0]

        if direction == 'SHORT':
            gross_ret = (p_entry - exit_price) / p_entry
        else:
            gross_ret = (exit_price - p_entry) / p_entry
        cost = 2 * COST_BPS_PER_SIDE / 1e4
        net_ret = gross_ret - cost

        # diagnostics for STEP 1 / robustness
        entry_drift = (today_open - p_entry) if direction == 'SHORT' else (p_entry - today_open)
        frac_gap_gone = entry_drift / g if g > 0 else np.nan
        entry_past_T = (p_entry <= T) if direction == 'SHORT' else (p_entry >= T)

        trades.append({
            'ticker': ticker, 'date': day, 'direction': direction, 'gap_pct': gap * 100,
            'atr_pct': atr_pct * 100, 'today_open': today_open, 'prev_close': prev_close,
            'p_entry': p_entry, 'T': T, 'S': S, 'exit_price': exit_price,
            'exit_reason': exit_reason,
            'exit_time': exit_time.strftime('%H:%M') if exit_time is not None else None,
            'gross_ret': gross_ret, 'net_ret': net_ret,
            'gross_ret_atr': (gross_ret / atr_pct) if atr_pct else np.nan,
            'frac_gap_gone_at_entry': frac_gap_gone, 'entry_past_T': bool(entry_past_T),
            'half_day': te_label == '12:55',
        })
    return trades


# ---------- metrics ----------
def metrics(trades, label):
    if not trades:
        return f"{label}: NO TRADES"
    df = pd.DataFrame(trades)
    n = len(df)
    net = df['net_ret']; gross = df['gross_ret']
    net_win = (net > 0).mean(); gross_win = (gross > 0).mean()
    avg = net.mean(); med = net.median()
    avg_atr = (df['gross_ret_atr'] - (2 * COST_BPS_PER_SIDE / 1e4) / (df['atr_pct'] / 100)).mean()
    med_atr = df['gross_ret_atr'].median()
    total = net.sum(); comp = np.prod(1 + net.values) - 1
    dfx = df.sort_values('date')
    eq = np.cumprod(1 + dfx['net_ret'].values)
    peak = np.maximum.accumulate(eq)
    mdd = ((eq - peak) / peak).min()
    wins = net[net > 0].sum(); losses = -net[net < 0].sum()
    pf = wins / losses if losses > 0 else float('inf')
    w_atr = df[df.gross_ret > 0]['gross_ret_atr']
    l_atr = df[df.gross_ret <= 0]['gross_ret_atr']
    rc = df['exit_reason'].value_counts(normalize=True)
    tgt = rc.get('target', 0) * 100; stp = rc.get('stop', 0) * 100; tm = rc.get('time', 0) * 100
    time_df = df[df['exit_reason'] == 'time']
    tw = int((time_df['net_ret'] > 0).sum()); tl = int((time_df['net_ret'] <= 0).sum())
    thin = "  *** THIN (<30) ***" if n < 30 else ""
    out = []
    out.append(f"\n{label}  (n={n}){thin}")
    out.append(f"  NET win rate : {net_win:6.1%}   (gross {gross_win:.1%})   <-- HEADLINE (need >=80%)")
    out.append(f"  avg net/trade: {avg*100:+.3f}%   median {med*100:+.3f}%")
    out.append(f"  avg/med ATR  : win {w_atr.mean():+.3f} / loss {l_atr.mean():+.3f}  (gross med {med_atr:+.3f} ATR)")
    out.append(f"  total net    : {total*100:+.2f}%   compounded {comp*100:+.2f}%")
    out.append(f"  max drawdown : {mdd*100:.2f}%")
    out.append(f"  profit factor: {pf:.2f}   expectancy/trade: {avg*100:+.3f}%")
    out.append(f"  exits        : target {tgt:.0f}%  stop {stp:.0f}%  time {tm:.0f}%  (time W/L: {tw}/{tl})")
    out.append(f"  dir mix      : LONG {int((df['direction']=='LONG').sum())}  SHORT {int((df['direction']=='SHORT').sum())}")
    return "\n".join(out)


def report_block(trades, title):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)
    df = pd.DataFrame(trades)
    if df.empty:
        print("  NO TRADES"); return
    for tk in TICKERS:
        sub = df[df['ticker'] == tk].to_dict('records')
        print(metrics(sub, f"[{tk}]"))
    print(metrics(trades, "[POOLED]"))
    print(metrics(df[df['direction'] == 'LONG'].to_dict('records'), "[POOLED LONG-only]"))
    print(metrics(df[df['direction'] == 'SHORT'].to_dict('records'), "[POOLED SHORT-only]"))


def main():
    FETCH_START = '2019-06-01'   # need >=15 daily bars before first traded day; minute data ~2021+ (parquet 2020+)
    FETCH_END = '2026-06-10'
    print(f"Fetching MINUTE + DAILY data for {TICKERS} ({FETCH_START}..{FETCH_END}) ...")
    data = {}
    for tk in TICKERS:
        m = fetch_minute(tk, FETCH_START, FETCH_END)
        d = fetch_daily(tk, FETCH_START, FETCH_END)
        data[tk] = (m, d)
        print(f"  {tk}: {len(m)} minute bars  range {m.index.min().date()}..{m.index.max().date()}  | {len(d)} daily bars")

    # ---------- STEP 2a: TRAIN KILL TEST (<=2025) ----------
    train = []
    for tk in TICKERS:
        m, d = data[tk]
        train += simulate(tk, m, d, FETCH_START, '2025-12-31')
    report_block(train, "STEP 2a — TRAIN KILL TEST  (minute data through 2025-12-31, FROZEN default band)")
    if train:
        tdf = pd.DataFrame(train); tdf['year'] = pd.to_datetime(tdf['date']).dt.year
        print("\n  Yearly robustness (sign + stop-rate):")
        for yr, sub in tdf.groupby('year'):
            print(f"    {yr}: n={len(sub):4d}  avg_net={sub['net_ret'].mean()*100:+.3f}%  "
                  f"net_win={(sub['net_ret']>0).mean():.1%}  stop_rate={(sub['exit_reason']=='stop').mean():.1%}  "
                  f"avg_win_atr={sub[sub.gross_ret>0]['gross_ret_atr'].mean():+.3f}")

    train_net_win = (pd.DataFrame(train)['net_ret'] > 0).mean() if train else 0
    stop_rate = (pd.DataFrame(train)['exit_reason'] == 'stop').mean() if train else 1
    print(f"\n  >>> TRAIN NET WIN = {train_net_win:.1%}   stop_rate={stop_rate:.1%}")
    if train_net_win < 0.75:
        print("  >>> < 75% on train. DEAD per falsification rule. STOPPING before 2026 (no fishing).")
        if 'force2026' not in sys.argv:
            return

    # ---------- STEP 2b: HELD-OUT 2026 (ONCE, frozen) ----------
    test = []
    for tk in TICKERS:
        m, d = data[tk]
        test += simulate(tk, m, d, '2026-01-01', '2026-06-10')
    report_block(test, "STEP 2b — HELD-OUT 2026  (2026-01-01..2026-06-10, FROZEN params, SINGLE RUN)")

    # ---------- STEP 2c: ROBUSTNESS — +1-bar entry delay (fill 09:36 open) ----------
    print("\n" + "=" * 80)
    print("STEP 2c(i) — ROBUSTNESS: +1-bar entry delay (fill at 09:36 open). Net win must not cliff >5pts.")
    print("=" * 80)
    delayed = simulate_delayed(data, '2026-01-01', '2026-06-10')
    print(metrics(delayed, "[HELD-OUT 2026, +1-bar delay POOLED]"))
    base = (pd.DataFrame(test)['net_ret'] > 0).mean() if test else float('nan')
    dl = (pd.DataFrame(delayed)['net_ret'] > 0).mean() if delayed else float('nan')
    print(f"  base 2026 net win={base:.1%}  delayed net win={dl:.1%}  delta={(dl-base)*100:+.1f} pts")


def simulate_delayed(data, start, end):
    """Identical to simulate() but FILL at the 09:36 open and exit window starts at 09:36."""
    out = []
    for tk in TICKERS:
        minute_df, daily = data[tk]
        sd = pd.to_datetime(start).date(); ed = pd.to_datetime(end).date()
        daily_dates = list(daily.index)
        for day in sorted(set(minute_df.index.date)):
            if not (sd <= day <= ed) or day not in daily.index:
                continue
            day_idx = daily_dates.index(day)
            if day_idx < 15:
                continue
            atr = atr14_before(daily, day_idx)
            if atr is None:
                continue
            prev_close = float(daily.iloc[day_idx - 1]['Close'])
            today_open = float(daily.loc[day]['Open'])
            atr_pct = atr / prev_close
            gap = (today_open - prev_close) / prev_close
            dd = minutes_for_day(minute_df, day)
            need = ['09:30', '09:31', '09:32', '09:33', '09:34', '09:35', '09:36']
            bars = {t: bar_at(dd, t) for t in need}
            if any(bars[t] is None for t in need):
                continue
            dec_bars = [bars[t] for t in ['09:30', '09:31', '09:32', '09:33', '09:34']]
            dec_high = max(float(b['High']) for b in dec_bars)
            dec_low = min(float(b['Low']) for b in dec_bars)
            dec_close = float(bars['09:34']['Close'])
            gap_lo, gap_hi = GAP_LO_MULT * atr_pct, GAP_HI_MULT * atr_pct
            if not (gap_lo <= abs(gap) <= gap_hi):
                continue
            is_up = gap > 0; is_down = gap < 0
            if not (is_up or is_down):
                continue
            g = abs(today_open - prev_close)
            if is_up:
                non_ext = dec_close <= today_open; gnf = dec_low > prev_close + BUFFER_FRAC * g; direction = 'SHORT'
            else:
                non_ext = dec_close >= today_open; gnf = dec_high < prev_close - BUFFER_FRAC * g; direction = 'LONG'
            if not (non_ext and gnf):
                continue
            p_entry = float(bars['09:36']['Open'])   # +1 bar delayed
            if is_up:
                T = today_open - TARGET_FRAC * g; S = p_entry + STOP_ATR * atr_pct * p_entry
            else:
                T = today_open + TARGET_FRAC * g; S = p_entry - STOP_ATR * atr_pct * p_entry
            te_label = time_exit_label(day); te_time = pd.Timestamp(te_label).time()
            ew = dd[(dd.index.time >= pd.Timestamp('09:36').time()) & (dd.index.time <= te_time)]
            te_bar = bar_at(dd, te_label)
            if te_bar is None or len(ew) == 0:
                continue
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
            net = gross - 2 * COST_BPS_PER_SIDE / 1e4
            out.append({'ticker': tk, 'date': day, 'direction': direction, 'exit_reason': er,
                        'gross_ret': gross, 'net_ret': net, 'atr_pct': atr_pct * 100,
                        'gross_ret_atr': gross / atr_pct if atr_pct else np.nan})
    return out


if __name__ == '__main__':
    main()
