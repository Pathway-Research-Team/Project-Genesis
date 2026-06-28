# [options-economist 2026-06-24] Throwaway: re-validate PW1 V6-gated 0DTE put-spread seller on REAL cached chains.
# Reason: pathway claims gate=0.50 -> QQQ +0.225 CI[+0.116,+0.326]; architect's recon says +0.027 CI spans 0.
#         I price the dollar layer myself: corrected settlement, 09:45 real chains, day-block CI, gate sweep.
# Revisit: stable read-only recon; nothing imported by serving/training/ledger.
import os, sys, glob, re
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_program as RP
CACHE = os.path.join(HERE, '.cache')
FEE = 0.02            # $/sh conservative (commissions+settlement)
WIDTH = 5.0
SHORT_PCT = 0.003     # pathway's 0.30%-OTM short strike
ENTRY = '09:45'

def load_min(tk):
    p = f"{CACHE}/min_{tk}_2019-06-01_2026-06-10.parquet"
    if os.path.exists(p):
        m = pd.read_parquet(p)
    else:  # SPY is split by year
        frames = [pd.read_parquet(f) for f in sorted(glob.glob(f"{CACHE}/min_{tk}_20??-01-01_20??-12-31.parquet"))]
        m = pd.concat(frames).sort_index()
        m = m[~m.index.duplicated(keep='first')]
    return m[(m.index.time >= pd.Timestamp('09:30').time()) & (m.index.time <= pd.Timestamp('16:00').time())]

def by_day_min(m):
    out = {}
    for k, v in m.groupby(pd.to_datetime(m.index).normalize()):
        out[int(pd.Timestamp(k).strftime('%Y%m%d'))] = v.sort_index()
    return out

def spot_at(md, hhmm):
    t = pd.Timestamp(hhmm).time(); sub = md[md.index.time <= t]
    return float(sub['Close'].iloc[-1]) if len(sub) else np.nan

def load_wf_probs():
    frames = []
    for f in sorted(glob.glob(f"{CACHE}/wf_preds_early_*_honest.parquet")):
        frames.append(pd.read_parquet(f))
    df = pd.concat(frames, ignore_index=True)
    df['day'] = pd.to_datetime(df['day']).dt.strftime('%Y%m%d').astype(int)
    return df[['ticker','day','prob']].drop_duplicates(['ticker','day'])

def build_trades(tk, probs):
    m = load_min(tk); bd = by_day_min(m)
    chain_days = sorted(int(re.search(rf'opt0dte_{tk}_(\d{{8}})\.parquet', f).group(1))
                        for f in glob.glob(f"{CACHE}/opt0dte_{tk}_*.parquet"))
    pmap = {int(r.day): float(r.prob) for r in probs[probs.ticker==tk].itertuples()}
    rows = []
    for day in chain_days:
        if day not in bd or day not in pmap:
            continue
        md = bd[day]
        spot0 = spot_at(md, ENTRY); eod = float(md['Close'].iloc[-1])
        if not (spot0 > 0 and eod > 0):
            continue
        ch = pd.read_parquet(f"{CACHE}/opt0dte_{tk}_{day}.parquet")
        if ch.empty:
            continue
        strikes = np.sort(ch['strike'].values)
        tgt = spot0 * (1 - SHORT_PCT)
        cand = strikes[strikes <= tgt]
        if len(cand) == 0:
            continue
        short_K = cand[-1]
        longs = strikes[strikes <= short_K - WIDTH]
        if len(longs) == 0:
            continue
        long_K = longs[-1]
        sb = float(ch.loc[ch['strike']==short_K,'bid'].iloc[0])
        la = float(ch.loc[ch['strike']==long_K,'ask'].iloc[0])
        credit = sb - la; w = short_K - long_K
        if credit <= 0 or credit >= w:
            continue
        owed = max(short_K-eod,0) - max(long_K-eod,0)   # CORRECTED per-spread settlement
        net = credit - owed - FEE
        rows.append(dict(day=day, year=day//10000, net=net, win=(eod>=short_K),
                         prob=pmap[day], credit=credit, owed=owed, risk=w-credit))
    return pd.DataFrame(rows)

def report(tag, df):
    if len(df) < 30:
        print(f"  {tag:30} n={len(df):4d}  UNDERPOWERED"); return None
    net = df['net'].values; days = df['day'].values
    boot = RP.block_boot_mean(net, days, reps=3000)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    win = float((df['win']).mean())
    avgW = net[net>0].mean() if (net>0).any() else 0.0
    avgL = net[net<0].mean() if (net<0).any() else 0.0
    flag = '  <== CI-low>0' if lo>0 else ''
    print(f"  {tag:30} n={len(df):4d} win={win:4.0%} exp={net.mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] avgW={avgW:+.3f} avgL={avgL:+.3f}{flag}")
    return dict(n=len(df), win=win, exp=float(net.mean()), lo=float(lo), hi=float(hi))

def random_drop_null(all_df, gate, reps=5000):
    """Null: keep a random subset of size == #gated days, compute its mean net.
       p = P(random_mean >= gated_mean). Tests whether the GATE (not random thinning) adds dollars."""
    gated = all_df[all_df['prob'] >= gate]
    if len(gated) < 30: return None
    g_mean = gated['net'].mean(); k = len(gated); pool = all_df['net'].values
    rng = np.random.default_rng(42)
    nulls = np.array([pool[rng.integers(0,len(pool),k)].mean() for _ in range(reps)])
    return g_mean, float(nulls.mean()), float((nulls >= g_mean).mean()), k

def main():
    probs = load_wf_probs()
    for tk in ['QQQ','SPY','IWM']:
        df = build_trades(tk, probs)
        print(f"\n{'='*100}\n{tk}  0.30%-OTM $5 put-spread, 09:45 real chain, corrected settle, +$0.02/sh fee")
        print(f"   chain-overlap-with-WF-prob days: n={len(df)}  span {df['day'].min()}..{df['day'].max()}")
        print(f"{'='*100}")
        report('NAIVE (all days)', df)
        for gate in [0.50, 0.55, 0.60, 0.65, 0.70]:
            g = df[df['prob']>=gate]
            r = report(f'GATE prob>= {gate:.2f}', g)
            if r:
                nd = random_drop_null(df, gate)
                if nd:
                    gm, nm, p, k = nd
                    print(f"       random-drop null (k={k}): gated_mean={gm:+.4f} null_mean={nm:+.4f} p(null>=gated)={p:.4f}")
        # per-year at gate 0.65 (pathway's honest tail per architect)
        print(f"   --- per-year @ gate 0.65 ---")
        g65 = df[df['prob']>=0.65]
        for y in sorted(g65['year'].unique()):
            yy = g65[g65['year']==y]
            if len(yy)>=10:
                print(f"     {y}: n={len(yy):3d} exp={yy['net'].mean():+.4f} win={yy['win'].mean():4.0%}")
            else:
                print(f"     {y}: n={len(yy):3d} (thin)")

if __name__ == '__main__':
    main()
