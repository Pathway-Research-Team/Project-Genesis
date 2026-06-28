"""DEEPER EDGE #2 — active trade management on the 0DTE put spread (take profit / cut losers vs hold-to-close).

[research-lab 2026-06-21] Holding every spread to the bitter end is what creates the fat-loss tail. Premium-
selling best practice: take profit at ~50% and stop losers early. Test it on the REAL intraday spread path
(15-min bid/ask for the two strikes), with conservative exit fills (buy back short @ ask, sell long @ bid).

Rules compared (entry 09:45, 0.30% OTM, $5 wide):
  HOLD            : settle at 4pm intrinsic (baseline)
  TP50            : close when buy-back cost <= 50% of credit (lock half)
  TP50+SL1/SL2    : also stop when loss reaches 1x / 2x the credit
Resumable: caches each contract's intraday path.

Run:  set -a && source .env.research.local && set +a ; export POLYGON_API_KEY=...
      ml/venv_theta/bin/python ml/experiments/active_mgmt.py SPY 2024-01-01 2026-06-10
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
import research_program as RP

CACHE = os.path.join(HERE, '.cache')
WIDTH = PS.WIDTH; FEE = PS.FEE; ENTRY = PS.ENTRY; SHORT_PCT = 0.003


def _d(day):
    s = str(day); return dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def path(ticker, day, K):
    fp = os.path.join(CACHE, f'p_{ticker}_{day}_{K:g}.parquet')
    if os.path.exists(fp):
        return pd.read_parquet(fp)
    try:
        q = PS.TC.client().option_history_quote(symbol=ticker, expiration=_d(day), date=_d(day), right='P',
                                                 strike=f'{K:g}', start_time='09:45:00', end_time='16:00:00', interval='15m')
    except Exception:
        pd.DataFrame().to_parquet(fp); return pd.DataFrame()
    if q is None or len(q) == 0:
        pd.DataFrame().to_parquet(fp); return pd.DataFrame()
    out = q[['timestamp', 'bid', 'ask']].copy(); out.to_parquet(fp); return out


def sim_day(ticker, day, spot, eod, tp_frac, sl_mult):
    ch = PS.chain_0945(day) if False else pd.read_parquet(os.path.join(CACHE, f'opt0dte_{ticker}_{day}.parquet'))
    if ch.empty:
        return None
    strikes = np.sort(ch['strike'].values)
    below = strikes[strikes <= spot * (1 - SHORT_PCT)]
    if len(below) == 0:
        return None
    short_K = below[-1]; longs = strikes[strikes <= short_K - WIDTH]
    if len(longs) == 0:
        return None
    long_K = longs[-1]
    sb = float(ch.loc[ch['strike'] == short_K, 'bid'].iloc[0]); la = float(ch.loc[ch['strike'] == long_K, 'ask'].iloc[0])
    credit = sb - la
    if credit <= 0 or credit >= WIDTH:
        return None
    ps = path(ticker, day, short_K); pl = path(ticker, day, long_K)
    exit_net = None
    if not ps.empty and not pl.empty:
        m = ps.merge(pl, on='timestamp', suffixes=('_s', '_l'))
        for _, r in m.iterrows():
            close_cost = float(r['ask_s']) - float(r['bid_l'])     # conservative: buy back short @ ask, sell long @ bid
            pnl = credit - close_cost
            if tp_frac and close_cost <= credit * (1 - tp_frac):
                exit_net = pnl - FEE; break
            if sl_mult and pnl <= -sl_mult * credit:
                exit_net = pnl - FEE; break
    if exit_net is None:
        owed = np.maximum(short_K - eod, 0) - np.maximum(long_K - eod, 0)
        exit_net = credit - owed - FEE
    return exit_net


def main():
    ticker = sys.argv[1] if len(sys.argv) > 1 else 'SPY'
    start = sys.argv[2] if len(sys.argv) > 2 else '2024-01-01'
    end = sys.argv[3] if len(sys.argv) > 3 else '2026-06-10'
    PS.TICKER = ticker
    mins = PS.spy_minute()
    byday = {int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
             for k, v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    days = [d for d in PS.odte_days(start, end) if d in byday]
    print(f"{ticker} active-mgmt {start}..{end}: {len(days)} days")

    rules = {'HOLD': (None, None), 'TP50': (0.5, None), 'TP50+SL1': (0.5, 1.0),
             'TP50+SL2': (0.5, 2.0), 'TP75+SL2': (0.75, 2.0)}
    res = {k: [] for k in rules}
    for i, day in enumerate(days):
        spot = PS.spot_at(byday[day], ENTRY); eod = float(byday[day]['Close'].iloc[-1])
        if not (spot > 0):
            continue
        for k, (tp, sl) in rules.items():
            n = sim_day(ticker, day, spot, eod, tp, sl)
            if n is not None:
                res[k].append(n)
        if (i + 1) % 100 == 0:
            print(f"  {i+1}/{len(days)}")

    print(f"\n{'rule':<12}{'n':>5}{'win':>6}{'exp/sh':>9}{'avgW':>8}{'avgL':>8}{'worst':>8}{'CVaR5%':>8}{'total':>9}")
    for k in rules:
        net = np.array(res[k])
        if len(net) < 20:
            print(f"{k:<12} thin"); continue
        p5 = np.percentile(net, 5); cvar = net[net <= p5].mean()
        aw = net[net > 0].mean(); al = net[net < 0].mean() if (net < 0).any() else 0
        print(f"{k:<12}{len(net):>5}{np.mean(net>0):>6.0%}{net.mean():>+9.3f}{aw:>+8.3f}{al:>+8.3f}"
              f"{net.min():>+8.2f}{cvar:>+8.2f}{net.sum():>+9.1f}")
    print("\nGOAL: a rule that RAISES exp or CUTS the tail (worst/CVaR/avgL) vs HOLD => better risk-adjusted.")


if __name__ == '__main__':
    main()
