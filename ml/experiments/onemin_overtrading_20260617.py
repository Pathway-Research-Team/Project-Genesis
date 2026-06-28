"""[research-lab loop 2026-06-17] Close the last honest GAP named in the FINAL report: the 1-minute
timeframe (pre-registered as a likely auto-kill on overtrading, but never actually run). Run it for real.

Pre-registered 1m criterion: "must survive realistic spread+slippage+overtrading or auto-kill."

(A) OVERTRADING STRESS — frequent 1m mean-reversion: every 1m bar with RSI(14,1m) < thr (oversold),
    enter next-bar open, exit after H minutes. Take EVERY signal (this is where 1m explodes the count).
    Report gross vs net at 2/5/10 bp and the trade count — the cost drag is the whole point.
(B) DIRECTION CHECK — first-of-day 1m ORB (30-min opening range) held to EOD, to confirm intraday
    direction is still a coin flip at 1m (not hiding at finer resolution).

SPY/QQQ/IWM, real Polygon 1m RTH bars 2019-06..2026-06. Reuses ORB/RP helpers.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O

CORE = ['SPY', 'QQQ', 'IWM']


def rth_1m(mdf):
    return mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) &
              (mdf.index.time < pd.Timestamp('16:00').time())]


def rsi_wilder(close, n=14):
    d = np.diff(close, prepend=close[0])
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    ru = pd.Series(up).ewm(alpha=1/n, adjust=False).mean().values
    rd = pd.Series(dn).ewm(alpha=1/n, adjust=False).mean().values
    rs = np.divide(ru, rd, out=np.full_like(ru, np.inf), where=rd > 0)
    return 100 - 100 / (1 + rs)


def freq_meanrev_1m(df1, thr=30, hold=15):
    """Every 1m oversold bounce: RSI<thr -> enter next-bar open, exit `hold` minutes later (or EOD).
    GROSS returns (cost applied later). One position at a time (no pyramiding)."""
    out = []
    for k, d in O.day_groups(df1):
        c = d['Close'].values; o = d['Open'].values
        if len(d) < hold + 5:
            continue
        rsi = rsi_wilder(c, 14)
        i = 1; n = len(d)
        while i < n - 1:
            if rsi[i] < thr:
                entry = o[i + 1]
                j = min(i + 1 + hold, n - 1)
                if entry > 0:
                    out.append(dict(date=k, gross=(c[j] - entry) / entry, year=pd.Timestamp(k).year))
                i = j + 1            # no overlapping positions
            else:
                i += 1
    return out


def main():
    print("Loading 1m RTH bars ...", flush=True)
    d1 = {tk: rth_1m(IE._load_minute(tk)) for tk in CORE}
    for tk in CORE:
        print(f"  {tk}: {len(d1[tk])} 1m RTH bars", flush=True)

    # ---------- (A) overtrading stress ----------
    print("\n=== (A) FREQUENT 1m MEAN-REVERSION (every RSI<thr bounce, exit +hold min) — overtrading stress ===")
    print(f"{'thr/hold':<12}{'trades':>8}{'tr/day':>8}{'gross/t':>10}{'net@2bp':>10}{'net@5bp':>10}{'net@10bp':>11}{'win@5bp':>9}")
    for thr in (25, 30, 35):
        for hold in (5, 15, 30):
            pooled = []
            for tk in CORE:
                pooled += freq_meanrev_1m(d1[tk], thr=thr, hold=hold)
            if len(pooled) < 100:
                continue
            g = np.array([t['gross'] for t in pooled])
            ndays = len(set((t['date'] for t in pooled)))
            tr_day = len(g) / max(ndays, 1)
            row = f"r<{thr},h{hold}"
            print(f"{row:<12}{len(g):>8}{tr_day:>8.1f}{g.mean()*100:>+9.3f}%"
                  f"{(g.mean()-2e-4)*100:>+9.3f}%{(g.mean()-5e-4)*100:>+9.3f}%{(g.mean()-10e-4)*100:>+10.3f}%"
                  f"{np.mean(g-5e-4>0):>9.0%}")

    # ---------- (B) direction check: first-of-day 1m ORB ----------
    print("\n=== (B) FIRST-OF-DAY 1m ORB (30-min OR, hold to EOD) — is direction a coin flip at 1m? ===")
    print(f"{'cell':<12}{'n':>7}{'%long':>7}{'win':>7}{'exp@5bp':>10}{'drift':>9}{'ci_lo':>9}{'nullP':>8}")
    for tk in CORE + ['POOLED']:
        tks = CORE if tk == 'POOLED' else [tk]
        pooled = []; pool_all = []; drift_longs = []
        for t in tks:
            tr = O.orb_trades(d1[t], or_minutes=30, buf_atr=0.0, kind='breakout')
            for x in tr:
                x['tk'] = t
            pooled += tr
            p = O.long_pool_net(d1[t], 30); pool_all.append(p); drift_longs.append(RP.expc(p))
        if len(pooled) < 40:
            print(f"{tk:<12}{len(pooled):>7}  (underpowered)"); continue
        O._POOL_CACHE[f"1m_orb_{tk}"] = np.concatenate(pool_all)
        res = O.adjudicate(f"1mORB-{tk}", pooled, float(np.mean(drift_longs)), tag=f"1m_orb_{tk}")
        print(f"{tk:<12}{res['n']:>7}{res['frac_long']:>7.0%}{res['win']:>7.0%}{res['exp']*100:>+9.3f}%"
              f"{res['drift']*100:>+8.3f}%{res['ci_lo']*100:>+8.3f}%{res['p_null']:>8.3f}")

    print("\nVERDICT: 1m is auto-killed if (A) net is negative once realistic cost is applied AND (B) ORB stays a coin flip.")


if __name__ == '__main__':
    main()
