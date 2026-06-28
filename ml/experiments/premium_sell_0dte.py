"""0DTE SPY bull-put-spread (premium selling) — the honest high-win-rate test.

[research-lab 2026-06-20] Directional intraday is exhausted (naked, regime-filtered, gamma-conditioned — all dead).
Premium selling is the ONE structure built for a 75-85% win rate. Test it for real, with the mission's own
warning front-and-center: high win rate is worthless if the rare breach days eat all the small credits.

STRUCTURE: each 0DTE day, at 09:45 ET sell a put ~X% OTM and buy a put `width` lower (defined risk).
  Conservative fills: SELL short @ bid, BUY long @ ask (cross the spread). Settle at the 4pm close (intrinsic).
  Cost: + $0.02/share (~$2/spread) for commissions/settlement.
  net/share = credit - owed - 0.02 ; credit = short_bid - long_ask ; owed = clip(short_K-eod,0,width)-clip(long_K-eod,0,width)
  WIN = spread expires fully OTM (spot_eod >= short_K -> keep full credit).
REGIME overlay: prior-day SPY GEX (from gex_history) -> positive(calm/mean-revert) vs negative(trend).
GATE: expectancy (mean net) > 0 with day-block CI lower bound > 0, AND the loss tail must not dominate.

Run:  set -a && source .env.research.local && set +a
      export POLYGON_API_KEY=...
      ml/venv_theta/bin/python ml/experiments/premium_sell_0dte.py 2023-01-01 2026-06-10
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import theta_client as TC

CACHE = os.path.join(HERE, '.cache')
ENTRY = '09:45'
FEE = 0.02                       # $/share, commissions+settlement, conservative
SHORT_PCTS = [0.003, 0.005, 0.0075]    # short strike ~0.3% / 0.5% / 0.75% OTM
WIDTH = 5.0                      # $ wide spread
TICKER = 'SPY'                   # set via argv[3] for QQQ/IWM


def spy_minute():
    m = IE._load_minute(TICKER)
    return m[(m.index.time >= pd.Timestamp('09:30').time()) & (m.index.time <= pd.Timestamp('16:00').time())]


def spot_at(mins_day, hhmm):
    t = pd.Timestamp(hhmm).time()
    sub = mins_day[mins_day.index.time <= t]
    return float(sub['Close'].iloc[-1]) if len(sub) else np.nan


def chain_0945(day):
    """Cached 09:45 0DTE put chain (one row/strike: bid, ask). day=int YYYYMMDD."""
    fp = os.path.join(CACHE, f'opt0dte_{TICKER}_{day}.parquet')
    if os.path.exists(fp):
        return pd.read_parquet(fp)
    import datetime as dt
    s = str(day); d = dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    try:
        q = TC.client().option_history_quote(symbol=TICKER, expiration=d, date=d, right='P', strike='*',
                                              start_time='09:45:00', end_time='09:46:00', interval='1m')
    except Exception:
        return pd.DataFrame()
    if q is None or len(q) == 0:
        pd.DataFrame().to_parquet(fp); return pd.DataFrame()
    q = q.sort_values('timestamp').drop_duplicates('strike', keep='first')
    out = q[['strike', 'bid', 'ask']].copy()
    out['strike'] = out['strike'].astype(float)
    out.to_parquet(fp)
    return out


def regime_map():
    fp = os.path.join(CACHE, f'gex_history_{TICKER}.parquet')
    if not os.path.exists(fp):
        return {}                                   # regime optional; 0 everywhere if no GEX for this ticker
    g = pd.read_parquet(fp).sort_index()
    dates = list(g.index.astype(int)); gex = g['gex'].values
    return {dates[i]: (1 if gex[i-1] > 0 else -1) for i in range(1, len(dates))}


def odte_days(start, end):
    exps = TC.client().option_list_expirations(symbol=TICKER)
    e = pd.to_datetime(exps['expiration'])
    e = e[(e >= pd.Timestamp(start)) & (e <= pd.Timestamp(end))]
    return [int(x.strftime('%Y%m%d')) for x in sorted(e)]


def backtest(start, end):
    mins = spy_minute()
    by_day = {int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
              for k, v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    reg = regime_map()
    days = odte_days(start, end)
    print(f"0DTE days {start}..{end}: {len(days)} candidates")

    trades = {p: [] for p in SHORT_PCTS}
    for n, day in enumerate(days):
        if day not in by_day:
            continue
        spot0 = spot_at(by_day[day], ENTRY)
        eod = float(by_day[day]['Close'].iloc[-1])
        if not (spot0 > 0 and eod > 0):
            continue
        ch = chain_0945(day)
        if ch.empty:
            continue
        strikes = np.sort(ch['strike'].values)
        for pct in SHORT_PCTS:
            tgt = spot0 * (1 - pct)
            cand = strikes[strikes <= tgt]
            if len(cand) == 0:
                continue
            short_K = cand[-1]
            longs = strikes[strikes <= short_K - WIDTH]
            if len(longs) == 0:
                continue
            long_K = longs[-1]
            sb = ch.loc[ch['strike'] == short_K, 'bid'].iloc[0]
            la = ch.loc[ch['strike'] == long_K, 'ask'].iloc[0]
            credit = sb - la
            w = short_K - long_K
            if credit <= 0 or credit >= w:
                continue
            owed = np.maximum(short_K - eod, 0) - np.maximum(long_K - eod, 0)
            net = credit - owed - FEE
            risk = w - credit
            trades[pct].append(dict(day=day, net=net, ror=net / risk, win=(eod >= short_K),
                                    credit=credit, regime=reg.get(day, 0)))
        if (n + 1) % 100 == 0:
            print(f"  {n+1}/{len(days)} days processed")
    return trades


def report(name, rows):
    if len(rows) < 30:
        print(f"  {name}: n={len(rows)} underpowered"); return
    rows = sorted(rows, key=lambda r: r['day'])          # chronological for the equity curve
    net = np.array([r['net'] for r in rows]); ror = np.array([r['ror'] for r in rows])
    win = np.mean([r['win'] for r in rows])
    boot = RP.block_boot_mean(net, np.arange(len(net)), reps=1500)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    avgW = net[net > 0].mean() if (net > 0).any() else 0
    avgL = net[net < 0].mean() if (net < 0).any() else 0
    # honest CLUSTERED-risk measures (the CI above understates this)
    eq = np.cumsum(net)
    maxdd = float((np.maximum.accumulate(eq) - eq).max())              # $/sh peak-to-trough on 1-lot
    worst_wk = float(min(pd.Series(net).rolling(5).sum().min(), net.min()))   # worst 5-day clustered loss
    tot = float(eq[-1])
    flag = '  <== POSITIVE-CI' if lo > 0 else ''
    print(f"  {name:22} n={len(rows):4d} win={win:4.0%} exp={net.mean():+.3f} CI[{lo:+.3f},{hi:+.3f}] "
          f"avgW={avgW:+.3f} avgL={avgL:+.3f} | total={tot:+.1f} maxDD={maxdd:.1f} worst5d={worst_wk:+.2f}{flag}")


def main():
    global TICKER
    start = sys.argv[1] if len(sys.argv) > 1 else '2023-01-01'
    end = sys.argv[2] if len(sys.argv) > 2 else '2026-06-10'
    if len(sys.argv) > 3:
        TICKER = sys.argv[3].upper()
    print(f"TICKER={TICKER}")
    trades = backtest(start, end)
    print("\n" + "=" * 110)
    print("0DTE SPY bull-put-spread — net $/share (credit kept minus breach minus fees). Held to 4pm settle.")
    print("=" * 110)
    for pct in SHORT_PCTS:
        rows = trades[pct]
        print(f"\nshort ~{pct*100:.2f}% OTM, ${WIDTH:.0f}-wide:")
        report('ALL', rows)
        report('POS-gamma', [r for r in rows if r['regime'] > 0])
        report('NEG-gamma', [r for r in rows if r['regime'] < 0])
    print("\nGATE: a cell is tradeable only if exp>0 AND CI lower bound >0 AND avgL/worst tail doesn't dwarf avgW.")


if __name__ == '__main__':
    main()
