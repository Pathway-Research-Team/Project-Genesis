"""XSP 0DTE iron condor — the clean cash-settled re-test (no assignment, settle exactly correct).

[research-lab 2026-06-22] After the SPY/QQQ settlement-bug fix left only a marginal edge, the one constructive
lead (per the audit) is XSP: cash-settled, European, PM-settled at the 4pm close -> NO assignment, and the
intrinsic settle is literally correct by construction. Trade-off: XSP bid/ask is wider than SPY's penny.

Method (cached, resumable):
  - 09:45 spot via put-call parity:  S ~ median over near-ATM strikes of [K + (call_mid - put_mid)]
  - strikes: short ~0.30% OTM each side, $5 wings (same as SPY/QQQ for comparability)
  - fills: sell short @ bid, buy long @ ask (conservative); fee $0.02/sh; 2 spreads
  - settle: CASH at 4pm XSP underlying (from greeks_eod underlying_price). CORRECT formula: max(0,..)-max(0,..)

Run: set -a && source .env.research.local && set +a; ml/venv_theta/bin/python ml/experiments/xsp_condor.py 2024-01-01 2026-06-10
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
W = 5.0; FEE = 0.02; OTM = 0.003; RNG = np.random.default_rng(7)
CACHE = os.path.join(HERE, '.cache')


def _d(day):
    s = str(day); return dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def chain(day, right):
    fp = os.path.join(CACHE, f'xsp_{right}_{day}.parquet')
    if os.path.exists(fp):
        return pd.read_parquet(fp)
    try:
        q = PS.TC.client().option_history_quote(symbol='XSP', expiration=_d(day), date=_d(day), right=right,
                                                strike='*', start_time='09:45:00', end_time='09:46:00', interval='1m')
    except Exception:
        pd.DataFrame().to_parquet(fp); return pd.DataFrame()
    if q is None or len(q) == 0:
        pd.DataFrame().to_parquet(fp); return pd.DataFrame()
    q = q.sort_values('timestamp').drop_duplicates('strike', keep='first')
    out = q[['strike', 'bid', 'ask']].copy(); out['strike'] = out['strike'].astype(float)
    out.to_parquet(fp); return out


def eod_spot(day):
    fp = os.path.join(CACHE, f'xsp_eod_{day}.parquet')
    if os.path.exists(fp):
        v = pd.read_parquet(fp); return float(v['s'].iloc[0]) if len(v) else None
    try:
        g = PS.TC.client().option_history_greeks_eod(symbol='XSP', expiration=_d(day), start_date=_d(day), end_date=_d(day), max_dte=1)
        s = float(g['underlying_price'].median()) if g is not None and len(g) else None
    except Exception:
        s = None
    pd.DataFrame({'s': [s] if s else []}).to_parquet(fp); return s


def spot_945(pch, cch):
    p = pch.copy(); c = cch.copy(); p['m'] = (p.bid + p.ask) / 2; c['m'] = (c.bid + c.ask) / 2
    m = p.merge(c, on='strike', suffixes=('_p', '_c'))
    m = m[(m['m_p'] > 0.05) & (m['m_c'] > 0.05)]
    if len(m) == 0:
        return None
    return float((m['strike'] + (m['m_c'] - m['m_p'])).median())


def sprd(ch, sK, lK):
    sb = ch.loc[ch.strike == sK, 'bid']; la = ch.loc[ch.strike == lK, 'ask']
    if sb.empty or la.empty:
        return None
    return float(sb.iloc[0]) - float(la.iloc[0])


def ci(x, days):
    uniq = np.unique(days); by = {d: x[days == d] for d in uniq}
    bs = [np.concatenate([by[d] for d in RNG.choice(uniq, len(uniq))]).mean() for _ in range(2000)]
    return np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def main():
    start = sys.argv[1] if len(sys.argv) > 1 else '2024-01-01'
    end = sys.argv[2] if len(sys.argv) > 2 else '2026-06-10'
    days = PS.odte_days(start, end)
    print(f"XSP condor {start}..{end}: {len(days)} candidate days", flush=True)
    rows = []
    for i, day in enumerate(days):
        pch = chain(day, 'P'); cch = chain(day, 'C')
        if pch.empty or cch.empty:
            continue
        spot = spot_945(pch, cch); eod = eod_spot(day)
        if spot is None or eod is None or not (spot > 0):
            continue
        pk = np.sort(pch.strike.values); ck = np.sort(cch.strike.values)
        pb = pk[pk <= spot * (1 - OTM)]; ca = ck[ck >= spot * (1 + OTM)]
        if len(pb) == 0 or len(ca) == 0:
            continue
        sP = pb[-1]; lP = pk[pk <= sP - W]; sC = ca[0]; lC = ck[ck >= sC + W]
        if len(lP) == 0 or len(lC) == 0:
            continue
        lP = lP[-1]; lC = lC[0]
        cp = sprd(pch, sP, lP); cc = sprd(cch, sC, lC)
        if cp is None or cc is None or cp <= 0 or cc <= 0:
            continue
        tot = cp + cc
        po = max(0, sP - eod) - max(0, lP - eod); co = max(0, eod - sC) - max(0, eod - lC)
        net = tot - po - co - 2 * FEE
        rows.append(dict(day=day, yr=int(str(day)[:4]), net=net, credit=tot, risk=W - tot))
        if (i + 1) % 100 == 0:
            print(f"  {i+1}/{len(days)}", flush=True)
    df = pd.DataFrame(rows)
    if len(df) < 30:
        print(f"insufficient XSP data (n={len(df)})"); return
    lo, hi = ci(df.net.values, df.day.values)
    print(f"\nXSP CONDOR (cash-settled, correct) — n={len(df)}")
    print(f"  exp {df.net.mean():+.4f}/sh  CI[{lo:+.4f},{hi:+.4f}]  win {(df.net>0).mean():.0%}  mean credit {df.credit.mean():.2f}")
    for y in sorted(df.yr.unique()):
        s = df[df.yr == y]
        if len(s) > 20:
            print(f"    {y}: {s.net.mean():+.4f}  win {(s.net>0).mean():.0%}  n{len(s)}")
    r = df[df.yr >= 2025]
    if len(r) > 30:
        rlo, rhi = ci(r.net.values, r.day.values)
        print(f"    2025-26: {r.net.mean():+.4f} CI[{rlo:+.4f},{rhi:+.4f}] n{len(r)}")
    print(f"\n  vs corrected SPY +0.068 / QQQ +0.087 (intrinsic, no-assignment). XSP wins only if richer premium beats wider spread.")


if __name__ == '__main__':
    main()
