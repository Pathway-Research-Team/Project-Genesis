"""[research-lab loop 2026-06-18] ORDER-FLOW signal test — the frontier after chart signals failed.
Question: does aggressor buy/sell imbalance (the tape) predict SPY's next 15-30 min, where momentum/RSI/VWAP/
volume/range did NOT? This is the genuine information edge real scalpers use; it is NOT in OHLCV bars.

Pull SPY trades (Polygon /v3/trades), classify aggressor by the TICK RULE (price > prev = buy, < = sell,
= carry), build 5-min ORDER-FLOW IMBALANCE = sum(signed size)/sum(size) in [-1,1], plus cumulative volume
delta (CVD) and its slope. Filter to regular-size trades (exclude size<=0 and block/auction prints >50k).
Test with the SAME framework as signal_survey (IC + extreme-decile forward 15/30-min return, day-block CI),
so it is directly comparable to the chart-signal result.

PILOT: last ~25 trading days (cached per day to .cache/ofi_SPY_*.parquet; resumable & expandable).
Tick-rule aggressor ~70-75% accurate vs true side — fine for a first read; upgrade to quote-rule if promising.
"""
import os, sys, time, json, urllib.request, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O

KEY = os.environ['POLYGON_API_KEY']
CACHE = os.path.join(HERE, '.cache')
RNG = np.random.default_rng(20260618)


def pull_day_trades(day):
    """day=date. Return DataFrame[ts(ns), price, size] of RTH trades, regular-size."""
    # RTH ET 09:30..16:00 -> UTC ns via tz-aware timestamp (handles DST correctly)
    start = pd.Timestamp(f"{day} 09:30", tz='America/New_York').value
    end = pd.Timestamp(f"{day} 16:00", tz='America/New_York').value
    url = (f"https://api.polygon.io/v3/trades/SPY?timestamp.gte={start}&timestamp.lt={end}"
           f"&order=asc&sort=timestamp&limit=50000&apiKey={KEY}")
    rows = []
    pages = 0
    while url and pages < 60:
        with urllib.request.urlopen(url, timeout=90) as r:
            j = json.loads(r.read().decode())
        for t in j.get('results', []):
            sz = t.get('size', 0) or 0
            if sz <= 0 or sz > 50000:
                continue
            rows.append((t['sip_timestamp'], t['price'], sz))
        pages += 1
        nu = j.get('next_url')
        url = nu + f"&apiKey={KEY}" if nu else None
    if not rows:
        return None
    df = pd.DataFrame(rows, columns=['ts', 'price', 'size'])
    return df


def day_ofi(day):
    """Cached per-day 5-min OFI bars: index=5min ET, cols [sgnvol, vol, close]."""
    fp = os.path.join(CACHE, f"ofi_SPY_{day.strftime('%Y%m%d')}.parquet")
    if os.path.exists(fp):
        return pd.read_parquet(fp)
    df = pull_day_trades(day)
    if df is None or len(df) < 100:
        return None
    # tick rule
    p = df['price'].values
    sign = np.zeros(len(p))
    last = 0
    dp = np.diff(p, prepend=p[0])
    for i in range(len(p)):
        if dp[i] > 0: last = 1
        elif dp[i] < 0: last = -1
        sign[i] = last
    df['sgn'] = sign * df['size']
    # to 5-min ET bars
    df['dt'] = pd.to_datetime(df['ts'], unit='ns', utc=True).dt.tz_convert('America/New_York')
    g = df.set_index('dt').resample('5min')
    out = pd.DataFrame({'sgnvol': g['sgn'].sum(), 'vol': g['size'].sum(), 'close': g['price'].last()}).dropna()
    out = out[(out.index.time >= pd.Timestamp('09:30').time()) & (out.index.time < pd.Timestamp('16:00').time())]
    try: out.to_parquet(fp)
    except Exception: pass
    return out


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0]); up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    ru = pd.Series(up).ewm(alpha=1/n, adjust=False).mean().values
    rd = pd.Series(dn).ewm(alpha=1/n, adjust=False).mean().values
    rs = np.divide(ru, rd, out=np.full_like(ru, np.inf), where=rd > 0)
    return 100 - 100/(1+rs)


def build(days, H=3):
    recs = []
    for day in days:
        o = day_ofi(day)
        if o is None or len(o) < 20:
            continue
        c = o['close'].values; sv = o['sgnvol'].values; vol = o['vol'].values
        ofi = sv / np.maximum(vol, 1)                     # per-bar imbalance [-1,1]
        cvd = np.cumsum(sv)                                # cumulative volume delta
        tt = o.index.time; n = len(o)
        for t in range(6, n):
            if t + H >= n:
                continue
            if not (pd.Timestamp('09:45').time() <= tt[t] <= pd.Timestamp('15:30').time()):
                continue
            fwd = (c[t+H] - c[t]) / c[t]
            recs.append(dict(
                ofi1=ofi[t],
                ofi3=np.mean(ofi[t-2:t+1]),
                cvd_slope=(cvd[t] - cvd[t-3]) / np.maximum(np.sum(vol[t-2:t+1]), 1),
                fwd=fwd, day=np.datetime64(day, 'D').astype('int64'),
            ))
    return pd.DataFrame(recs)


def decile_edge(df, sig):
    x = df[sig].values; f = df['fwd'].values; days = df['day'].values
    hi = np.percentile(x, 90); lo = np.percentile(x, 10)
    def stat(mask, direction):
        if mask.sum() < 20: return None
        fr = f[mask] * direction
        boot = RP.block_boot_mean(fr, days[mask], reps=400); clo, chi = np.percentile(boot, [2.5, 97.5])
        return dict(n=int(mask.sum()), mean=fr.mean(), hit=np.mean(fr > 0), lo=clo, hi=chi)
    return stat(x >= hi, +1), stat(x <= lo, -1)


def main():
    # last ~25 trading days from the 5m cache
    idx = pd.to_datetime(O.to_5m_rth(IE._load_minute('SPY')).index).normalize().tz_localize(None)
    alldays = sorted(set(d.date() for d in idx))
    days = alldays[-25:]
    print(f"Order-flow PILOT: {len(days)} days {days[0]}..{days[-1]} (pulling SPY trades, cached)...", flush=True)
    t0 = time.time()
    got = 0
    for d in days:
        o = day_ofi(d)
        if o is not None: got += 1
    print(f"  pulled/cached {got}/{len(days)} days in {time.time()-t0:.0f}s", flush=True)
    for H, lbl in [(3, '15min'), (6, '30min')]:
        df = build(days, H=H)
        if len(df) < 50:
            print(f"\n{lbl}: only {len(df)} rows — underpowered"); continue
        print(f"\n===== ORDER FLOW vs forward {lbl}  (n={len(df)} rows, {len(days)} days) =====")
        print(f"{'signal':<11}{'IC':>8}  TOP-decile(WITH sign)            BOT-decile(AGAINST)")
        for s in ['ofi1', 'ofi3', 'cvd_slope']:
            ic = np.corrcoef(df[s], df['fwd'])[0, 1]
            top, bot = decile_edge(df, s)
            def fmt(d):
                if d is None: return f"{'n/a':>32}"
                fl = '*' if d['lo'] > 0 else ' '
                return f"fwd{d['mean']*100:+.3f}% hit{d['hit']*100:>3.0f}% CI[{d['lo']*100:+.3f},{d['hi']*100:+.3f}]{fl}"
            print(f"{s:<11}{ic:>+8.3f}  {fmt(top)}  {fmt(bot)}")
        print("  ('*' = day-block CI excludes 0). Compare to chart signals (all IC~0, no '*').")


if __name__ == '__main__':
    main()
