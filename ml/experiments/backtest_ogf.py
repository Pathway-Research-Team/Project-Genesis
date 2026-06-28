"""
OGF — Opening-Gap Fade-to-PDC — honest intraday backtest.
Tickers: SPY, QQQ, IWM. Hourly bars from Polygon (adjusted=true), daily for prev_close + ATR.

# [ml-engineer 2026-06-15] OGF gap-fade backtest with strict one-bar decision/fill gap.
# Reason: certify or falsify a >=80% per-trade win-rate + net-profitable intraday signal honestly.
# Revisit: stable (experiment; not a production trainer).

STEP 0 ALIGNMENT FINDING (verified in step0_*.py, see report):
  - Polygon hourly bars are CLOCK-HOUR-ANCHORED: 09:00, 10:00, 11:00, ... ET.
  - The "09:00" hourly bar (09:00-10:00 clock) MIXES premarket 09:00-09:30 with RTH 09:30-10:00,
    so its Open is CONTAMINATED (off the true RTH open by up to ~50bp). DO NOT use it as today_open.
  - The DAILY bar Open == the 09:30 RTH minute Open exactly (all tickers) => use DAILY Open as today_open.
    Same basis as prev_close (prior DAILY Close, adjusted=true). No fabricated gap.
  - Per inventor's clock-anchored rule: DECISION BAR = the 10:00 hourly bar (clean RTH 10:00-11:00),
    read only at its CLOSE (11:00 ET). FILL = OPEN of the 11:00 hourly bar (11:00-12:00). One-bar gap.
  - Half-days (early close 13:00 ET): real last RTH bar is the 13:00 bar; a 16:00 settlement print exists
    and is EXCLUDED. Time-exit uses the real last RTH bar close.

LEAKAGE GATE (all 6 enforced in code; grep the tags [GATE-n]):
  1 decision bar (10:00) != fill bar (11:00) — strict one-bar gap.
  2 atr_pct uses only 14 DAILY bars strictly before today (no forward/centered).
  3 prev_close = prior DAILY close; today_open = DAILY open (== true RTH open); both adjusted=true, same basis.
  4 bracket evaluated chronologically; first touch closes; STOP-first tie-break; no later bar overrides.
  5 exact tz path (tz_localize UTC -> convert NY); half-days use real last RTH bar.
  6 each trade assigned to its ENTRY date's window; params frozen pre-2026 before any 2026 run.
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

# ---- frozen params (default band) ----
GAP_LO_MULT = 0.30   # gap_lo = 0.30 * atr_pct
GAP_HI_MULT = 1.10   # gap_hi = 1.10 * atr_pct
EXT_MULT    = 0.50   # non-extension band, target half-gap uses 0.50*g
STOP_ATR    = 0.60   # stop = 0.60 * atr_pct beyond today_open
TARGET_FRAC = 0.50   # target = half the gap distance toward PDC
COST_BPS_PER_SIDE = 1.0   # 1bp/side -> 2bp round trip net


def _get(url, params, tries=5):
    for i in range(tries):
        r = requests.get(url, params=params)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            time.sleep(2 + 2 * i)
            continue
        time.sleep(1)
    r.raise_for_status()


def fetch_hourly(ticker, start, end):
    all_data = []
    cur = pd.to_datetime(start)
    end_ts = pd.to_datetime(end)
    while cur < end_ts:
        ce = min(cur + timedelta(days=60), end_ts)
        url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/hour/{cur.strftime('%Y-%m-%d')}/{ce.strftime('%Y-%m-%d')}"
        data = _get(url, {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API})
        if 'results' in data:
            all_data.extend(data['results'])
        cur = ce + timedelta(days=1)
    df = pd.DataFrame(all_data)
    if df.empty:
        return df
    df['datetime'] = pd.to_datetime(df['t'], unit='ms')
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    df = df.drop_duplicates('datetime').set_index('datetime')
    # [GATE-5] exact tz path from backtest_v6.py
    df.index = df.index.tz_localize('UTC').tz_convert('America/New_York')
    return df[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()


def fetch_daily(ticker, start, end):
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start}/{end}"
    data = _get(url, {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API})
    df = pd.DataFrame(data['results'])
    df['date'] = pd.to_datetime(df['t'], unit='ms').dt.date
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    return df.set_index('date')[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()


def atr14_before(daily, day_idx):
    """[GATE-2] ATR14 = mean TrueRange over the 14 daily bars STRICTLY BEFORE today (indices day_idx-14..day_idx-1).
    TR_i = max(H-L, |H-prevC|, |L-prevC|). Needs prev close => need >=15 prior bars."""
    if day_idx < 15:
        return None
    trs = []
    for k in range(day_idx - 14, day_idx):  # strictly before today
        h = daily.iloc[k]['High']
        l = daily.iloc[k]['Low']
        pc = daily.iloc[k - 1]['Close']
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return float(np.mean(trs))


def rth_hourly_for_day(hourly, day):
    """RTH hourly bars 09:00..16:00 clock. Returns dict by hour and the ordered intraday-trade bars
    (10:00 onward, excluding any post-13:00 settlement gap on half-days)."""
    dstart = pd.Timestamp(day).tz_localize('America/New_York').replace(hour=9, minute=0)
    dend = pd.Timestamp(day).tz_localize('America/New_York').replace(hour=16, minute=30)
    bars = hourly[(hourly.index >= dstart) & (hourly.index <= dend)]
    by_hour = {ts.hour: bars.loc[ts] for ts in bars.index}
    return bars, by_hour


def simulate(ticker, hourly, daily, start_date, end_date):
    """Yield one trade dict per qualifying OGF setup whose ENTRY falls in [start,end]."""
    sd = pd.to_datetime(start_date).date()
    ed = pd.to_datetime(end_date).date()
    daily_dates = list(daily.index)
    trades = []

    trading_days = sorted(set(hourly.index.date))
    for day in trading_days:
        if not (sd <= day <= ed):
            continue
        if day not in daily.index:
            continue
        day_idx = daily_dates.index(day)
        if day_idx < 15:   # need 14 prior daily for ATR + its prev close
            continue

        atr = atr14_before(daily, day_idx)
        if atr is None:
            continue

        # [GATE-3] prev_close = prior DAILY close; today_open = DAILY open (== true RTH open, same basis)
        prev_close = float(daily.iloc[day_idx - 1]['Close'])
        today_open = float(daily.loc[day]['Open'])
        atr_pct = atr / prev_close
        gap = (today_open - prev_close) / prev_close

        bars, by_hour = rth_hourly_for_day(hourly, day)
        # need 10:00 decision bar and 11:00 fill bar present
        if 10 not in by_hour or 11 not in by_hour:
            continue

        dec = by_hour[10]              # decision bar (10:00-11:00 RTH), read at its close
        bar1_high = float(dec['High'])
        bar1_low = float(dec['Low'])
        bar1_close = float(dec['Close'])

        gap_lo = GAP_LO_MULT * atr_pct
        gap_hi = GAP_HI_MULT * atr_pct
        in_band = gap_lo <= abs(gap) <= gap_hi
        if not in_band:
            continue

        is_up = gap > 0
        is_down = gap < 0
        if not (is_up or is_down):
            continue

        if is_up:
            non_extension = (bar1_close <= today_open) and (bar1_high < today_open * (1 + EXT_MULT * atr_pct))
            gap_not_filled = bar1_low > prev_close
            direction = 'SHORT'
        else:
            non_extension = (bar1_close >= today_open) and (bar1_low > today_open * (1 - EXT_MULT * atr_pct))
            gap_not_filled = bar1_high < prev_close
            direction = 'LONG'

        if not (non_extension and gap_not_filled):
            continue

        # ---- entry [GATE-1]: fill at OPEN of 11:00 bar (bar AFTER decision bar) ----
        fill_bar = by_hour[11]
        p_entry = float(fill_bar['Open'])

        # ---- bracket levels ----
        g = abs(today_open - prev_close)
        if is_up:
            T = today_open - TARGET_FRAC * g
            S = today_open + STOP_ATR * atr_pct * today_open
        else:
            T = today_open + TARGET_FRAC * g
            S = today_open - STOP_ATR * atr_pct * today_open

        # ---- chronological exit [GATE-4] from fill bar (11:00) to last RTH bar ----
        # ordered exit bars: 11:00,12:00,13:00,(14:00),(15:00) and last RTH bar; exclude 16:00 settlement
        # last RTH bar = last hour <=15 present (13:00 on half-days, 15:00 on normal days)
        rth_hours = sorted([h for h in by_hour if 9 <= h <= 15])
        exit_hours = [h for h in rth_hours if h >= 11]
        last_rth_hour = exit_hours[-1]

        exit_price = None
        exit_reason = None
        exit_hour = None
        for h in exit_hours:
            bar = by_hour[h]
            bh = float(bar['High'])
            bl = float(bar['Low'])
            bo = float(bar['Open'])
            if is_up:  # SHORT: target below (T<open), stop above (S>open)
                target_hit = bl <= T
                stop_hit = bh >= S
                gap_through_stop = bo >= S
                gap_through_tgt = bo <= T
                if gap_through_stop:           # opened beyond stop -> fill stop at open (worse)
                    exit_price, exit_reason, exit_hour = bo, 'stop', h; break
                if target_hit and stop_hit:    # [GATE-4] same-bar tie -> STOP first (worst case)
                    exit_price, exit_reason, exit_hour = S, 'stop', h; break
                if stop_hit:
                    exit_price, exit_reason, exit_hour = S, 'stop', h; break
                if gap_through_tgt:            # opened beyond target -> fill at open (no better)
                    exit_price, exit_reason, exit_hour = bo, 'target', h; break
                if target_hit:
                    exit_price, exit_reason, exit_hour = T, 'target', h; break
            else:      # LONG: target above (T>open), stop below (S<open)
                target_hit = bh >= T
                stop_hit = bl <= S
                gap_through_stop = bo <= S
                gap_through_tgt = bo >= T
                if gap_through_stop:
                    exit_price, exit_reason, exit_hour = bo, 'stop', h; break
                if target_hit and stop_hit:
                    exit_price, exit_reason, exit_hour = S, 'stop', h; break
                if stop_hit:
                    exit_price, exit_reason, exit_hour = S, 'stop', h; break
                if gap_through_tgt:
                    exit_price, exit_reason, exit_hour = bo, 'target', h; break
                if target_hit:
                    exit_price, exit_reason, exit_hour = T, 'target', h; break

        if exit_price is None:
            # time exit at last RTH bar close (real last bar, half-day safe)
            exit_price = float(by_hour[last_rth_hour]['Close'])
            exit_reason = 'time'
            exit_hour = last_rth_hour

        # ---- returns (signed by direction) ----
        if direction == 'SHORT':
            gross_ret = (p_entry - exit_price) / p_entry
        else:
            gross_ret = (exit_price - p_entry) / p_entry
        cost = 2 * COST_BPS_PER_SIDE / 1e4   # round-trip
        net_ret = gross_ret - cost

        trades.append({
            'ticker': ticker, 'date': day, 'direction': direction, 'gap_pct': gap * 100,
            'atr_pct': atr_pct * 100, 'today_open': today_open, 'prev_close': prev_close,
            'p_entry': p_entry, 'T': T, 'S': S, 'exit_price': exit_price,
            'exit_reason': exit_reason, 'exit_hour': exit_hour,
            'gross_ret': gross_ret, 'net_ret': net_ret,
            'gross_ret_atr': (gross_ret / atr_pct) if atr_pct else np.nan,
        })
    return trades


# ---------- metrics ----------
def metrics(trades, label):
    if not trades:
        return f"{label}: NO TRADES"
    df = pd.DataFrame(trades)
    n = len(df)
    net = df['net_ret']
    gross = df['gross_ret']
    net_win = (net > 0).mean()
    gross_win = (gross > 0).mean()
    avg = net.mean(); med = net.median()
    total = net.sum()
    comp = np.prod(1 + net.values) - 1
    # max drawdown on compounded equity (chronological)
    dfx = df.sort_values('date')
    eq = np.cumprod(1 + dfx['net_ret'].values)
    peak = np.maximum.accumulate(eq)
    mdd = ((eq - peak) / peak).min()
    wins = net[net > 0].sum()
    losses = -net[net < 0].sum()
    pf = wins / losses if losses > 0 else float('inf')
    expectancy = avg  # per-trade net
    rc = df['exit_reason'].value_counts(normalize=True)
    tgt = rc.get('target', 0) * 100
    stp = rc.get('stop', 0) * 100
    tm = rc.get('time', 0) * 100
    time_df = df[df['exit_reason'] == 'time']
    tw = (time_df['net_ret'] > 0).sum()
    tl = (time_df['net_ret'] <= 0).sum()
    thin = "  *** THIN (<30) ***" if n < 30 else ""
    out = []
    out.append(f"\n{label}  (n={n}){thin}")
    out.append(f"  NET win rate : {net_win:6.1%}   (gross {gross_win:.1%})   <-- HEADLINE (need >=80%)")
    out.append(f"  avg net/trade: {avg*100:+.3f}%   median {med*100:+.3f}%")
    out.append(f"  total net    : {total*100:+.2f}%   compounded {comp*100:+.2f}%")
    out.append(f"  max drawdown : {mdd*100:.2f}%")
    out.append(f"  profit factor: {pf:.2f}   expectancy/trade: {expectancy*100:+.3f}%")
    out.append(f"  exits        : target {tgt:.0f}%  stop {stp:.0f}%  time {tm:.0f}%  (time W/L: {tw}/{tl})")
    out.append(f"  dir mix      : LONG {int((df['direction']=='LONG').sum())}  SHORT {int((df['direction']=='SHORT').sum())}")
    return "\n".join(out)


def report_block(trades, title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)
    df = pd.DataFrame(trades)
    if df.empty:
        print("  NO TRADES")
        return
    for tk in TICKERS:
        sub = df[df['ticker'] == tk].to_dict('records')
        print(metrics(sub, f"[{tk}]"))
    print(metrics(trades, "[POOLED]"))
    # long/short split pooled
    print(metrics(df[df['direction'] == 'LONG'].to_dict('records'), "[POOLED LONG-only]"))
    print(metrics(df[df['direction'] == 'SHORT'].to_dict('records'), "[POOLED SHORT-only]"))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'all'
    # full fetch range — 5yr history; extra lookback for ATR
    FETCH_START = '2019-01-01'
    FETCH_END = '2026-06-10'

    print("Fetching data (hourly + daily) for", TICKERS, "...")
    data = {}
    for tk in TICKERS:
        h = fetch_hourly(tk, FETCH_START, FETCH_END)
        d = fetch_daily(tk, FETCH_START, FETCH_END)
        data[tk] = (h, d)
        print(f"  {tk}: {len(h)} hourly bars, {len(d)} daily bars, "
              f"hourly range {h.index.min().date()}..{h.index.max().date()}")

    # ---------- STEP 1: TRAIN-FIRST KILL TEST (<=2025 only) ----------
    train_trades = []
    for tk in TICKERS:
        h, d = data[tk]
        train_trades += simulate(tk, h, d, FETCH_START, '2025-12-31')
    report_block(train_trades, "STEP 1 — TRAIN KILL TEST  (full history through 2025-12-31, frozen default band)")

    # full-history per-ticker already inside report_block. Also yearly sign check.
    if train_trades:
        tdf = pd.DataFrame(train_trades)
        tdf['year'] = pd.to_datetime(tdf['date']).dt.year
        print("\n  Yearly avg net return / trade (robustness sign check):")
        for yr, sub in tdf.groupby('year'):
            print(f"    {yr}: n={len(sub):4d}  avg_net={sub['net_ret'].mean()*100:+.3f}%  "
                  f"net_win={ (sub['net_ret']>0).mean():.1%}  stop_rate={(sub['exit_reason']=='stop').mean():.1%}")

    train_net_win = (pd.DataFrame(train_trades)['net_ret'] > 0).mean() if train_trades else 0
    print(f"\n  >>> TRAIN NET WIN RATE = {train_net_win:.1%}")
    if train_net_win < 0.75:
        print("  >>> < 75% on train. Idea likely DEAD. STOPPING before touching 2026 (no fishing).")
        if mode != 'force2026':
            return

    # ---------- STEP 2: HELD-OUT 2026 (once, frozen params) ----------
    test_trades = []
    for tk in TICKERS:
        h, d = data[tk]
        test_trades += simulate(tk, h, d, '2026-01-01', '2026-06-10')
    report_block(test_trades, "STEP 2 — HELD-OUT 2026  (2026-01-01..2026-06-10, FROZEN params, single run)")

    # ---------- STEP 3: ROBUSTNESS — +1 extra bar delay on entry ----------
    print("\n" + "=" * 78)
    print("STEP 3a — ROBUSTNESS: entry delayed ONE EXTRA bar (decision 10:00, fill 12:00 open)")
    print("  (cliff >5 pts in net win rate = microstructure artifact => kill)")
    print("=" * 78)
    delayed = run_delayed(data, '2026-01-01', '2026-06-10')
    print(metrics(delayed, "[HELD-OUT 2026, +1 bar delay POOLED]"))
    base_pool = (pd.DataFrame(test_trades)['net_ret'] > 0).mean() if test_trades else float('nan')
    del_pool = (pd.DataFrame(delayed)['net_ret'] > 0).mean() if delayed else float('nan')
    print(f"  base 2026 net win={base_pool:.1%}  delayed net win={del_pool:.1%}  "
          f"delta={ (del_pool-base_pool)*100:+.1f} pts")


def run_delayed(data, start, end):
    """Same OGF logic but fill at OPEN of the 12:00 bar (one extra bar), exits from 12:00 onward."""
    out = []
    for tk in TICKERS:
        h, d = data[tk]
        sd = pd.to_datetime(start).date(); ed = pd.to_datetime(end).date()
        daily = d; daily_dates = list(daily.index)
        for day in sorted(set(h.index.date)):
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
            bars, by_hour = rth_hourly_for_day(h, day)
            if 10 not in by_hour or 12 not in by_hour:
                continue
            dec = by_hour[10]
            bar1_high, bar1_low, bar1_close = float(dec['High']), float(dec['Low']), float(dec['Close'])
            gap_lo, gap_hi = GAP_LO_MULT * atr_pct, GAP_HI_MULT * atr_pct
            if not (gap_lo <= abs(gap) <= gap_hi):
                continue
            is_up = gap > 0; is_down = gap < 0
            if not (is_up or is_down):
                continue
            if is_up:
                non_ext = (bar1_close <= today_open) and (bar1_high < today_open * (1 + EXT_MULT * atr_pct))
                gnf = bar1_low > prev_close; direction = 'SHORT'
            else:
                non_ext = (bar1_close >= today_open) and (bar1_low > today_open * (1 - EXT_MULT * atr_pct))
                gnf = bar1_high < prev_close; direction = 'LONG'
            if not (non_ext and gnf):
                continue
            p_entry = float(by_hour[12]['Open'])   # +1 bar delayed fill
            g = abs(today_open - prev_close)
            if is_up:
                T = today_open - TARGET_FRAC * g; S = today_open + STOP_ATR * atr_pct * today_open
            else:
                T = today_open + TARGET_FRAC * g; S = today_open - STOP_ATR * atr_pct * today_open
            rth_hours = sorted([hh for hh in by_hour if 9 <= hh <= 15])
            exit_hours = [hh for hh in rth_hours if hh >= 12]
            if not exit_hours:
                continue
            last_rth = exit_hours[-1]
            ep = er = None
            for hh in exit_hours:
                bar = by_hour[hh]; bh, bl, bo = float(bar['High']), float(bar['Low']), float(bar['Open'])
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
                ep, er = float(by_hour[last_rth]['Close']), 'time'
            gross = (p_entry - ep) / p_entry if direction == 'SHORT' else (ep - p_entry) / p_entry
            net = gross - 2 * COST_BPS_PER_SIDE / 1e4
            out.append({'ticker': tk, 'date': day, 'direction': direction,
                        'exit_reason': er, 'gross_ret': gross, 'net_ret': net})
    return out


if __name__ == '__main__':
    main()
