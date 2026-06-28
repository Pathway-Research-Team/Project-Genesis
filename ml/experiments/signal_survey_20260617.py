"""[research-lab loop 2026-06-17] OPTIONS-SCALPING pivot — "what to look for" signal survey.
Spec: ~$1000/position, ~3 trades/day, 0DTE SPY options. Spread ~0.7% vs ~8%/5min option moves, fills instant
at that size -> the ONLY open question is: does any signal PREDICT SPY's short-horizon (15-30 min) direction?
(We proved the hours-horizon is a coin flip; the minutes-horizon is untested.)

Survey candidate signals on SPY 5m RTH bars (2019-2026, real). For each: information coefficient (corr with
forward return) AND the selective view that matters for "3 trades/day" — the EXTREME-decile forward move:
mean forward return, directional hit rate, and magnitude (options pay on size). Day-block bootstrap CI on the
extreme-decile mean so we know if it's real. The signals that survive = what to look for.

No-lookahead: every signal uses only data up to bar t; forward return is t -> t+H within the same day.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O

RNG = np.random.default_rng(20260617)


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0]); up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    ru = pd.Series(up).ewm(alpha=1/n, adjust=False).mean().values
    rd = pd.Series(dn).ewm(alpha=1/n, adjust=False).mean().values
    rs = np.divide(ru, rd, out=np.full_like(ru, np.inf), where=rd > 0)
    return 100 - 100/(1+rs)


def build(df5, H=3):
    """Per-bar signals (no lookahead) + forward H-bar return (same day). Returns a tidy DataFrame."""
    recs = []
    for k, d in O.day_groups(df5):
        if len(d) < 20:
            continue
        o = d['Open'].values; h = d['High'].values; l = d['Low'].values; c = d['Close'].values; v = d['Volume'].values
        tp = (h+l+c)/3; vwap = np.cumsum(tp*v)/np.maximum(np.cumsum(v), 1)
        r = rsi(c, 14)
        atr = pd.Series(h-l).rolling(14, min_periods=3).mean().values
        volma = pd.Series(v).rolling(20, min_periods=5).mean().values
        volsd = pd.Series(v).rolling(20, min_periods=5).std().values
        tt = d.index.time
        n = len(d)
        for t in range(8, n):                       # need history for signals
            if t + H >= n:                          # forward must stay same day
                continue
            if not (pd.Timestamp('09:45').time() <= tt[t] <= pd.Timestamp('15:30').time()):
                continue
            fwd = (c[t+H] - c[t]) / c[t]
            recs.append(dict(
                mom1=(c[t]-c[t-1])/c[t-1],
                mom3=(c[t]-c[t-3])/c[t-3],
                mom6=(c[t]-c[t-6])/c[t-6],
                volz=(v[t]-volma[t])/volsd[t] if volsd[t] > 0 else 0.0,
                rangez=(h[t]-l[t])/atr[t] if atr[t] > 0 else 0.0,
                distvwap=(c[t]-vwap[t])/vwap[t],
                rsi=r[t],
                opendrive=(c[t]-o[0])/o[0],
                fwd=fwd, day=np.datetime64(pd.Timestamp(k).date(), 'D').astype('int64'),
            ))
    return pd.DataFrame(recs)


def decile_edge(df, sig, fwd='fwd', signed=True):
    """Top & bottom decile forward stats. If signed, 'directional' = trade in the sign of the signal
    (top decile -> long, bottom -> short) and report the directional forward return."""
    x = df[sig].values; f = df[fwd].values; days = df['day'].values
    hi = np.percentile(x, 90); lo = np.percentile(x, 10)
    top = x >= hi; bot = x <= lo
    def stat(mask, direction):
        fr = f[mask] * direction
        if mask.sum() < 30:
            return None
        boot = RP.block_boot_mean(fr, days[mask], reps=400)
        clo, chi = np.percentile(boot, [2.5, 97.5])
        return dict(n=int(mask.sum()), mean=fr.mean(), hit=np.mean(fr > 0), lo=clo, hi=chi,
                    absmove=np.mean(np.abs(f[mask])))
    return stat(top, +1), stat(bot, -1)


def main():
    df5 = O.to_5m_rth(IE._load_minute('SPY'))
    print(f"SPY 5m RTH bars: {len(df5)}  {df5.index.min()}..{df5.index.max()}")
    SIGS = ['mom1', 'mom3', 'mom6', 'volz', 'rangez', 'distvwap', 'rsi', 'opendrive']
    for H, lbl in [(3, '15min'), (6, '30min')]:
        df = build(df5, H=H)
        print(f"\n================ FORWARD HORIZON {lbl} ({H} bars), n={len(df)} signal-rows ================")
        print(f"{'signal':<11}{'IC(corr)':>9}  | TOP-decile(trade WITH sign)         | BOT-decile(trade AGAINST)")
        print(f"{'':<11}{'':>9}  |  fwd%   hit   CI95            |  fwd%   hit   CI95")
        rows = []
        for s in SIGS:
            ic = np.corrcoef(df[s], df['fwd'])[0, 1]
            top, bot = decile_edge(df, s)
            def fmt(d):
                if d is None: return f"{'n/a':>30}"
                flag = '*' if d['lo'] > 0 else ' '
                return f"{d['mean']*100:>+6.3f}% {d['hit']*100:>3.0f}% [{d['lo']*100:+.3f},{d['hi']*100:+.3f}]{flag}"
            print(f"{s:<11}{ic:>+9.3f}  | {fmt(top)} | {fmt(bot)}")
            rows.append((s, ic, top, bot))
        # call out signals whose extreme-decile directional forward return has CI>0 (real, tradeable hint)
        print("  ('*' = day-block CI excludes 0 -> a real directional edge in that decile)")
        wins = []
        for s, ic, top, bot in rows:
            for d, side in [(top, 'TOP→long'), (bot, 'BOT→short')]:
                if d and d['lo'] > 0:
                    wins.append(f"{s} {side}: +{d['mean']*100:.3f}%/{lbl} hit {d['hit']*100:.0f}% absmove {d['absmove']*100:.2f}%")
        print("  EDGES FOUND:" + ("\n    - " + "\n    - ".join(wins) if wins else " none with CI>0 at this horizon"))


if __name__ == '__main__':
    main()
