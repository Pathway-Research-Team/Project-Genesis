"""[research-lab loop 2026-06-18] SELL-SIDE test: defined-risk 0DTE SPY PUT CREDIT SPREAD.
Sell an OTM put (collect premium), buy a put $5 lower (caps the loss). Wins if SPY stays above the short
strike at the close (= most days, given median daily move ~0.35%). The honest question: does the steady
credit beat the rare capped-loss day, AFTER the real bid-ask spread on both legs?

Entry @09:35 real fills: sell short put at BID, buy long put at ASK (credit = short_bid - long_ask).
Hold to expiry (0DTE): value owed = max(Kshort-close,0) - max(Klong-close,0). P&L = credit - value.
Max risk = width - credit. Reports per OTM offset: win%, avg win/loss ($), expectancy ($ & % of max risk).
Runs under ml/venv_theta. Reads .cache/cspread_days.parquet.
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import theta_client as TC

CACHE = os.path.join(HERE, '.cache')
WIDTH = 5
OFFSETS = [0.004, 0.006, 0.008]
c = TC.client()


def put_quote_open(day_str, strike):
    fp = os.path.join(CACHE, f"oqP_{day_str}_{strike}.parquet")
    if os.path.exists(fp):
        try: q = pd.read_parquet(fp)
        except Exception: return None, None
    else:
        day = dt.datetime.strptime(day_str, '%Y%m%d').date()
        try:
            q = c.option_history_quote('SPY', expiration=day, interval='1m', date=day,
                                       strike=str(strike), right='P',
                                       start_time='09:30:00', end_time='16:00:00')
        except Exception:
            return None, None
        if q is None or len(q) == 0:
            return None, None
        q = q[(q['bid'] > 0) & (q['ask'] > 0)].copy()
        q['min'] = pd.to_datetime(q['timestamp']).dt.strftime('%H:%M') if 'timestamp' in q.columns else None
        try: q.to_parquet(fp)
        except Exception: pass
    s = q.dropna(subset=['min']); s = s[s['min'] >= '09:35']
    if len(s) == 0:
        return None, None
    return float(s['bid'].iloc[0]), float(s['ask'].iloc[0])   # (bid, ask) at open


def main():
    tab = pd.read_parquet(os.path.join(CACHE, 'cspread_days.parquet'))
    print(f"PUT CREDIT SPREAD, {len(tab)} days, ${WIDTH}-wide, hold-to-expiry, real fills @09:35", flush=True)
    for off in OFFSETS:
        pnls = []; credits = []; breaches = 0; skipped = 0
        for _, r in tab.iterrows():
            spot = r['spot']; close = r['close']
            Ks = int(round(spot * (1 - off))); Kl = Ks - WIDTH
            sb, sa = put_quote_open(r['day'], Ks)     # short put bid/ask
            lb, la = put_quote_open(r['day'], Kl)     # long put bid/ask
            if sb is None or lb is None:
                skipped += 1; continue
            credit = sb - la                          # sell short@bid, buy long@ask
            if credit <= 0:
                skipped += 1; continue
            owed = max(Ks - close, 0) - max(Kl - close, 0)   # expiry value (intrinsic)
            pnl = (credit - owed) * 100                       # $ per 1 spread
            pnls.append(pnl); credits.append(credit * 100)
            if close < Ks: breaches += 1
        if len(pnls) < 8:
            print(f"  offset {off*100:.1f}% OTM: n={len(pnls)} (thin, skipped {skipped})"); continue
        x = np.array(pnls); win = np.mean(x > 0)
        aw = x[x > 0].mean() if (x > 0).any() else 0; al = x[x < 0].mean() if (x < 0).any() else 0
        avg_credit = np.mean(credits); maxrisk = WIDTH * 100 - avg_credit
        exp = x.mean()
        print(f"  offset {off*100:.1f}% OTM (short~{(1-off)*100:.1f}% spot): n={len(x)} "
              f"win={win*100:.0f}% breach={breaches}  avgCredit=${avg_credit:.0f} "
              f"avgWin=${aw:.0f} avgLoss=${al:.0f}  EXP=${exp:+.0f}/spread ({exp/maxrisk*100:+.1f}% of ${maxrisk:.0f} risk)")
    print("\nRead: high win% expected; EXP is the honest bottom line net of real bid-ask on both legs.")
    print("Positive EXP = the variance-risk-premium edge survives costs; negative = the spread eats the small credit.")


if __name__ == '__main__':
    main()
