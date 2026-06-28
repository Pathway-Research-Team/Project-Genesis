"""[research-lab loop 2026-06-17] Cross-asset generalization test of the lab's one real finding.
Does "intraday direction is a coin flip; the drift lives overnight" hold ACROSS ASSET CLASSES, or is it
equity-index-specific? Decompose daily returns into overnight (close->open) vs intraday (open->close) for the
MISSION's optional tickers — DIA, XLK, XLF, XLE (equity), TLT (bonds), GLD (gold) — vs SPY/QQQ/IWM.

HYPOTHESIS WORTH CHECKING: a non-equity (TLT/GLD) might carry a genuine POSITIVE intraday drift (unlike
equities, where intraday ~= 0). If so, that ETF is a real new intraday lead worth minute-data study.

Daily official-auction OHLC. Missing tickers fetched from Polygon daily aggregates (adjusted) and cached.
Gross legs + cost sensitivity; per the lab, the judge is dollars net of cost vs the overnight benchmark.
"""
import os, sys, json, time, urllib.request
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP

CACHE = os.path.join(HERE, 'confluence', '.cache')
API = os.environ['POLYGON_API_KEY']
START = pd.Timestamp('2010-01-01')
CORE = ['SPY', 'QQQ', 'IWM']
EXTRA = ['DIA', 'XLK', 'XLF', 'XLE', 'TLT', 'GLD']


def fetch_daily(tk, frm='2004-01-01', to='2026-06-16'):
    url = (f"https://api.polygon.io/v2/aggs/ticker/{tk}/range/1/day/{frm}/{to}"
           f"?adjusted=true&sort=asc&limit=50000&apiKey={API}")
    with urllib.request.urlopen(url, timeout=60) as r:
        j = json.loads(r.read().decode())
    res = j.get('results', [])
    if not res:
        return None
    df = pd.DataFrame(res)
    df['datetime'] = pd.to_datetime(df['t'], unit='ms')
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    df = df.set_index('datetime')[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()
    return df


def load_any(tk):
    import glob
    g = sorted(glob.glob(f"{CACHE}/daily_{tk}_*.parquet"))
    if g:
        df = pd.read_parquet(g[-1])[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()
    else:
        print(f"  fetching {tk} from Polygon ...", flush=True)
        df = fetch_daily(tk)
        if df is None:
            return None
        out = f"{CACHE}/daily_{tk}_2004-01-01_2026-06-16.parquet"
        try:
            df.to_parquet(out)
        except Exception as e:
            print(f"   (cache write skipped: {e})")
        time.sleep(13)   # be polite to free tier
    idx = df.index.tz_localize(None) if getattr(df.index, 'tz', None) is not None else df.index
    return df[idx >= START]


def ann(m):
    return (1 + m) ** 252 - 1


def main():
    rows = []
    for tk in CORE + EXTRA:
        df = load_any(tk)
        if df is None or len(df) < 500:
            print(f"{tk}: NO/short data"); continue
        o = df['Open'].values; c = df['Close'].values
        prev_c = np.r_[np.nan, c[:-1]]
        on = o / prev_c - 1.0
        idr = c / o - 1.0
        full = c / prev_c - 1.0
        v = ~np.isnan(on)
        on, idr, full = on[v], idr[v], full[v]
        rows.append(dict(tk=tk, n=len(on),
                         on_m=on.mean(), on_w=np.mean(on > 0), on_ann=ann(on.mean()),
                         id_m=idr.mean(), id_w=np.mean(idr > 0), id_ann=ann(idr.mean()),
                         full_ann=ann(full.mean()),
                         id_net5=idr.mean() - 5e-4, id_net2=idr.mean() - 2e-4,
                         on_net5=on.mean() - 5e-4,
                         start=str(df.index.min().date())))

    print("\n" + "=" * 124)
    print(f"{'ticker':<7}{'n':>6}{'start':>12} | {'ON/day':>9}{'ON win':>8}{'ON ann':>8} | "
          f"{'ID/day':>9}{'ID win':>8}{'ID ann':>8} | {'ID net5/d':>10}{'ID net2/d':>10}  intraday verdict")
    print("=" * 124)
    for r in rows:
        # is intraday a coin flip / negative net cost, or a real positive drift?
        idv = ("POS-DRIFT?" if r['id_net2'] > 0 and r['id_w'] > 0.52 else
               "coin flip / neg-net")
        print(f"{r['tk']:<7}{r['n']:>6}{r['start']:>12} | {r['on_m']*100:>+8.4f}%{r['on_w']:>8.1%}{r['on_ann']*100:>+7.1f}% | "
              f"{r['id_m']*100:>+8.4f}%{r['id_w']:>8.1%}{r['id_ann']*100:>+7.1f}% | "
              f"{r['id_net5']*100:>+9.4f}%{r['id_net2']*100:>+9.4f}%  {idv}")

    print("\nReading: ON=overnight (close->open), ID=intraday (open->close). 'ID net5/2' = intraday leg net of 5/2bp.")
    print("Hypothesis check: any ticker with POSITIVE intraday net-of-cost drift + ID win>52% = a real new intraday lead.")
    # explicit call-out
    leads = [r for r in rows if r['id_net2'] > 0 and r['id_w'] > 0.52]
    if leads:
        print("\n*** POSSIBLE INTRADAY LEADS (positive intraday leg net 2bp, win>52%): " +
              ', '.join(f"{r['tk']} (ID {r['id_ann']*100:+.1f}%/yr, win {r['id_w']:.0%})" for r in leads))
    else:
        print("\n*** NO ticker has a positive intraday leg net of cost — the 'drift lives overnight' finding GENERALIZES across all asset classes tested.")


if __name__ == '__main__':
    main()
