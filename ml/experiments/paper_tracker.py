"""Forward PAPER-TRADING tracker for the 0DTE put-spread plan — the last gate before real capital.

[research-lab 2026-06-21] Replays the EXACT live logic (risk_engine sizing + safeguards) day by day on real
(settled) ThetaData, with NO money at risk, and accumulates a running paper equity curve. Run it once per
trading day going forward; after ~2-3 months you have a real out-of-sample track record to compare vs the
backtest expectation — that's how you find out if it survives live BEFORE risking a dollar.

Usage:
    set -a && source .env.research.local && set +a ; export POLYGON_API_KEY=...
    ml/venv_theta/bin/python ml/experiments/paper_tracker.py log 20260618      # paper-trade one settled day
    ml/venv_theta/bin/python ml/experiments/paper_tracker.py status            # show the equity curve & stats
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
import risk_engine as RE
import iron_condor as IC

CACHE = os.path.join(HERE, '.cache')
LEDGER = os.path.join(CACHE, 'paper_ledger.parquet')
START_EQUITY = 100_000.0
RISK_FRAC = 0.04                 # safeguarded sizing for the paper test
TICKERS = ['SPY', 'QQQ']         # IWM dropped (CI straddled 0)


def load_ledger():
    return pd.read_parquet(LEDGER) if os.path.exists(LEDGER) else pd.DataFrame()


def prior_vix(day):
    v = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet')).sort_index()
    v.index = [int(pd.Timestamp(d).strftime('%Y%m%d')) for d in v.index]
    days = list(v.index)
    if day not in days:
        return None
    i = days.index(day)
    return float(v['VIX'].iloc[i - 1]) if i > 0 else None


def settle_condor(psK, plK, pcr, csK, clK, ccr, eod):
    """Net per share for the iron condor at 4pm intrinsic. Only one side can breach."""
    w = RE.CONFIG['width']
    put_owed = np.maximum(psK - eod, 0) - np.maximum(plK - eod, 0)
    call_owed = np.maximum(eod - csK, 0) - np.maximum(eod - clK, 0)
    return (pcr + ccr) - put_owed - call_owed - 2 * RE.CONFIG['fee_per_share']


def log_day(day):
    led = load_ledger()
    if len(led) and (led['day'] == day).any():
        print(f"{day} already logged."); return
    equity = float(led['equity'].iloc[-1]) if len(led) else START_EQUITY
    peak = float(led['peak'].max()) if len(led) else START_EQUITY
    vixp = prior_vix(day)
    if vixp is None:
        print(f"{day}: not a trading day / no VIX."); return
    rows = []
    for tk in TICKERS:
        PS.TICKER = tk
        mins = PS.spy_minute()
        byday = {int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
                 for k, v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
        if day not in byday:
            continue
        spot = PS.spot_at(byday[day], PS.ENTRY); eod = float(byday[day]['Close'].iloc[-1])
        put_chain = PS.chain_0945(day); call_chain = IC.call_chain(tk, day)
        if put_chain.empty or call_chain.empty or not (spot > 0):
            continue
        plan = RE.daily_plan(equity, peak, vixp, spot, put_chain, call_chain, risk_frac=RISK_FRAC)
        if not plan['trade']:
            rows.append(dict(day=day, ticker=tk, traded=False, note=plan['reason'], pnl=0.0))
            continue
        # reconstruct both sides to settle the condor
        p = RE.pick_put_spread(put_chain, spot); c = RE.pick_call_spread(call_chain, spot)
        net_sh = settle_condor(p[0], p[1], p[2], c[0], c[1], c[2], eod)
        pnl = net_sh * 100 * plan['contracts']
        equity += pnl
        rows.append(dict(day=day, ticker=tk, traded=True, contracts=plan['contracts'],
                         put=f"{int(p[0])}/{int(p[1])}", call=f"{int(c[0])}/{int(c[1])}",
                         credit=round(p[2] + c[2], 2), eod=round(eod, 2), pnl=round(pnl, 0),
                         note='WIN' if net_sh > 0 else 'loss'))
    peak = max(peak, equity)
    for r in rows:
        r['equity'] = round(equity, 0); r['peak'] = round(peak, 0)
    out = pd.concat([led, pd.DataFrame(rows)], ignore_index=True)
    out.to_parquet(LEDGER)
    print(f"{day}: " + " | ".join(f"{r['ticker']} {'$'+format(r['pnl'],',.0f') if r['traded'] else 'skip('+r['note'][:18]+')'}" for r in rows)
          + f"  ->  equity ${equity:,.0f}")


def status():
    led = load_ledger()
    if led.empty:
        print("No paper trades logged yet. Run: paper_tracker.py log <YYYYMMDD>"); return
    eq = led.groupby('day')['equity'].last()
    traded = led[led['traded'] == True]
    wins = (traded['note'] == 'WIN').sum(); n = len(traded)
    peak = led['peak'].max(); curdd = (eq.iloc[-1] - peak) / peak
    ret = eq.iloc[-1] / START_EQUITY - 1
    print(f"PAPER TRACK ({len(eq)} days, {n} trades): equity ${eq.iloc[-1]:,.0f}  ({ret:+.1%})")
    print(f"  win rate {wins}/{n} = {wins/max(n,1):.0%}  |  current drawdown {curdd:+.1%}  |  peak ${peak:,.0f}")
    print("  (compare vs backtest: ~77-84% win, ~+53%/yr at 4% SPY+QQQ. Need ~2-3 months for signal.)")


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if cmd == 'log':
        log_day(int(sys.argv[2]))
    else:
        status()
