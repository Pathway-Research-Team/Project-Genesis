"""SEPARATE MODEL — BUY 0DTE volatility (long straddle) on high-volatility day-types.

[research-lab 2026-06-22] User idea: a long-vol model that profits on big-move days (hedges the condor).
Honest test: buy the ATM 0DTE straddle at 09:45 (long call + long put), hold to the 4pm close. You profit
ONLY if the realized move exceeds the premium you paid (i.e. the market UNDER-priced the move). Bucket by
day-type to see if any reliably under-prices: ALL / OPEX / post-big-move / gap-day / high-prior-VIX.

net/share = |eod − K| − (call_ask + put_ask) − 2*fee     (buy at ask = conservative; held to expiry)
Positive bucket = a real long-vol edge AND a natural condor hedge. SPY, cached chains, no API.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
import iron_condor as IC

FEE = PS.FEE


def atm(chain, spot):
    k = chain['strike'].values
    K = k[np.argmin(np.abs(k - spot))]
    r = chain.loc[chain['strike'] == K]
    return K, float(r['ask'].iloc[0])      # buy at ask


def main():
    PS.TICKER = 'SPY'
    mins = PS.spy_minute()
    byday = {int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
             for k, v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    days = sorted(d for d in PS.odte_days('2022-01-01', '2026-06-10') if d in byday)
    opex = set(int(x) for x in pd.read_parquet(os.path.join(HERE, '.cache', 'opex_dates.parquet'))
               ['date'].dt.strftime('%Y%m%d'))
    vix = pd.read_parquet(os.path.join(HERE, '.cache', 'vix_termstructure.parquet')).sort_index()
    vix.index = [int(pd.Timestamp(d).strftime('%Y%m%d')) for d in vix.index]
    vmap = {list(vix.index)[i]: float(vix['VIX'].iloc[i - 1]) for i in range(1, len(vix))}

    rows = []
    prev_close = None; prev_move = None
    for day in days:
        d = byday[day]; spot = PS.spot_at(d, PS.ENTRY); eod = float(d['Close'].iloc[-1])
        op = float(d['Open'].iloc[0]); hi = float(d['High'].max()); lo = float(d['Low'].min())
        if not (spot > 0):
            prev_close = eod; prev_move = abs(eod - op) / op; continue
        pch = PS.chain_0945(day); cch = IC.call_chain('SPY', day)
        if pch.empty or cch.empty:
            prev_close = eod; prev_move = abs(eod - op) / op; continue
        Kp, pa = atm(pch, spot); Kc, ca = atm(cch, spot)
        K = Kp
        premium = pa + ca
        intrinsic = abs(eod - K)
        net = intrinsic - premium - 2 * FEE
        gap = abs(spot - prev_close) / prev_close if prev_close else 0
        rows.append(dict(day=day, net=net, prem=premium, ror=net / premium if premium > 0 else 0,
                         opex=(day in opex), gap=gap, prev_move=(prev_move or 0),
                         vix=vmap.get(day, np.nan)))
        prev_close = eod; prev_move = abs(eod - op) / op

    df = pd.DataFrame(rows)
    def show(name, sub):
        if len(sub) < 20:
            print(f"  {name:<24} n={len(sub)} (thin)"); return
        print(f"  {name:<24} n={len(sub):>4}  win={np.mean(sub['net']>0):>4.0%}  "
              f"avg_net/sh={sub['net'].mean():>+6.3f}  avg_ROR={sub['ror'].mean():>+6.1%}  "
              f"prem={sub['prem'].mean():>4.2f}")
    print(f"BUY 0DTE ATM straddle, SPY {len(df)} days — does any day-type UNDER-price the move?\n")
    print("  (positive avg_net = buying vol pays = market under-priced the move on those days)\n")
    show("ALL days", df)
    show("OPEX days", df[df['opex']])
    show("post-big-move (>1.5%)", df[df['prev_move'] > 0.015])
    show("gap day (>0.5%)", df[df['gap'] > 0.005])
    show("high prior VIX (>20)", df[df['vix'] > 20])
    show("high prior VIX (>25)", df[df['vix'] > 25])
    show("calm prior VIX (<15)", df[df['vix'] < 15])
    print("\nVERDICT: if every bucket is NEGATIVE, buying vol loses everywhere (market prices it efficiently) -> "
          "it's a HEDGE (costs a drag, pays on crashes), not a standalone profit model. A positive bucket = a real long-vol edge.")


if __name__ == '__main__':
    main()
