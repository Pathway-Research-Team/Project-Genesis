"""[research-lab loop 2026-06-17] THE gamma-regime test — now that Theta options data is live.
Data-shopping-cart's #1 untested hypothesis: dealer gamma sets the intraday regime.
  NEGATIVE dealer gamma -> dealers trade WITH the move -> intraday TRENDS (morning move continues).
  POSITIVE dealer gamma -> dealers fade the move -> intraday MEAN-REVERTS / PINS (morning move reverses).

No-lookahead: classify trading day t by the EOD GEX of day t-1 (known before t's open).

Mechanism test: corr(morning move, rest-of-day move) by regime — should be >0 in neg-gamma, <0 in pos-gamma.
Trade test (dollar-first, net 5bp): at 11:00 ET, take a position to the close —
  neg-gamma day: FOLLOW the morning move (dir = sign(11:00 - open))
  pos-gamma day: FADE   the morning move (dir = -sign(11:00 - open))
Battery: conditional expectancy net cost, vs same-window drift, random-direction null, year, per-ticker.
Runs on whatever days exist in gex_history_{tk}.parquet (grows as the background backfill accrues).
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O

CORE = ['SPY', 'QQQ', 'IWM']
COST = RP.COST
CACHE = os.path.join(HERE, '.cache')
RNG = np.random.default_rng(20260617)
DECISION = '11:00'   # after the morning range; ~1.5h of session left to the close


def load_gex(tk):
    fp = os.path.join(CACHE, f'gex_history_{tk}.parquet')
    if not os.path.exists(fp):
        return None
    g = pd.read_parquet(fp)
    g.index = pd.to_datetime(g.index.astype(int).astype(str), format='%Y%m%d')
    return g.sort_index()


def day_intraday(df5):
    """date -> (open, price@11:00, close) for each RTH day."""
    Tt = pd.Timestamp(DECISION).time()
    out = {}
    for k, d in O.day_groups(df5):
        t = d.index.time
        ab = np.where(t <= Tt)[0]
        if len(ab) == 0 or ab[-1] + 1 >= len(d):
            continue
        ti = ab[-1]
        out[pd.Timestamp(k).date()] = (d['Open'].values[0], d['Open'].values[ti + 1], d['Close'].values[-1])
    return out


def build(tk):
    g = load_gex(tk)
    if g is None or len(g) < 5:
        return None
    di = day_intraday(O.to_5m_rth(IE._load_minute(tk)))
    # prior-day gex -> today regime (no lookahead)
    gdays = list(g.index)
    rows = []
    for i in range(1, len(gdays)):
        today = gdays[i].date()
        prev_gex = g['gex'].values[i - 1]
        if today not in di:
            continue
        op, p11, cl = di[today]
        if op <= 0 or p11 <= 0:
            continue
        morning = (p11 - op) / op
        rest = (cl - p11) / p11
        rows.append(dict(date=today, prev_gex=prev_gex, morning=morning, rest=rest,
                         year=today.year))
    return pd.DataFrame(rows)


def regime_stats(df, label):
    if len(df) < 10:
        return f"  {label:<10} n={len(df):3d}  (underpowered)"
    m = df['morning'].values; r = df['rest'].values
    cc = np.corrcoef(m, r)[0, 1] if len(df) > 2 else np.nan
    # trade: follow (neg-gamma) or fade (pos-gamma) handled by caller via 'dir'
    return cc, m, r


def main():
    have = {tk: build(tk) for tk in CORE}
    have = {tk: v for tk, v in have.items() if v is not None and len(v)}
    if not have:
        print("No GEX history yet — backfill still warming up. Re-run next iteration.")
        return
    for tk in have:
        print(f"{tk}: {len(have[tk])} aligned GEX-days  "
              f"{have[tk]['date'].min()}..{have[tk]['date'].max()}  "
              f"(neg-gamma {np.mean(have[tk]['prev_gex']<0):.0%})")
    alldf = pd.concat(have.values(), ignore_index=True)
    print(f"\nPOOLED n={len(alldf)} aligned day-rows. NOTE: preliminary until backfill completes (~1000 days target).")

    # ---- mechanism: corr(morning, rest) by regime ----
    print("\n=== MECHANISM: corr(morning move, rest-of-day move) by prior-day gamma regime ===")
    neg = alldf[alldf['prev_gex'] < 0]; pos = alldf[alldf['prev_gex'] >= 0]
    for lab, sub in [('NEG-gamma', neg), ('POS-gamma', pos)]:
        if len(sub) > 5:
            cc = np.corrcoef(sub['morning'], sub['rest'])[0, 1]
            print(f"  {lab}: n={len(sub):4d}  corr(M,R)={cc:+.3f}   (hypothesis: NEG>0 trend, POS<0 revert)")

    # ---- trade test: net 5bp expectancy by regime ----
    print("\n=== TRADE: 11:00->close, follow on NEG-gamma / fade on POS-gamma, net 5bp ===")
    def trade_net(sub, mode):
        m = sub['morning'].values; r = sub['rest'].values
        d = np.sign(m) if mode == 'follow' else -np.sign(m)
        net = d * r - COST
        return net[d != 0]
    rows = []
    for lab, sub, mode in [('NEG-follow', neg, 'follow'), ('POS-fade', pos, 'fade'),
                           ('NEG-fade(ctrl)', neg, 'fade'), ('POS-follow(ctrl)', pos, 'follow')]:
        net = trade_net(sub, mode)
        if len(net) < 10:
            print(f"  {lab:<18} n={len(net):3d} (underpowered)"); continue
        days = np.array([np.datetime64(d, 'D').astype('int64') for d in sub['date'].values[:len(net)]])
        boot = RP.block_boot_mean(net, days, reps=600) if len(net) >= 20 else np.array([net.mean()])
        lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
        print(f"  {lab:<18} n={len(net):4d}  exp={net.mean()*100:+.3f}%/t  win={np.mean(net>0):.0%}  "
              f"CI95[{lo*100:+.3f},{hi*100:+.3f}]  {'EDGE?' if lo>0 else ''}")
        rows.append((lab, net))
    print("\nVerdict logic: the hypothesis SURVIVES only if NEG-follow AND POS-fade are both positive with CI>0,")
    print("and beat their control (NEG-fade / POS-follow). Otherwise gamma regime adds no tradeable intraday edge.")


if __name__ == '__main__':
    main()
