# [live-replication-analyst 2026-06-22] Throwaway: data-quality audit of cached 0DTE chains 2025-2026.
# Reason: validate bid/ask cleanliness before trusting condor expectancy.
# Revisit: throwaway, imported by nothing.
import os, glob
import numpy as np, pandas as pd
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache')

def trading_days_set():
    v = pd.read_parquet(os.path.join(CACHE,'vix_termstructure.parquet')).sort_index()
    d = pd.to_datetime(v.index)
    return set(int(x.strftime('%Y%m%d')) for x in d if x.year in (2025,2026) and x <= pd.Timestamp('2026-06-17'))

def audit(ticker, kind, prefix):
    files = sorted(glob.glob(os.path.join(CACHE, f'{prefix}_{ticker}_2025*.parquet')) +
                   glob.glob(os.path.join(CACHE, f'{prefix}_{ticker}_2026*.parquet')))
    empties=0; nrows=[]; locked=0; crossed=0; zerobid=0; zeroask=0; widequote=0; days=[]; nan_cnt=0
    spreads_pctl=[]
    for f in files:
        day = int(os.path.basename(f).split('_')[-1].split('.')[0]); days.append(day)
        df = pd.read_parquet(f)
        if df.empty: empties+=1; continue
        nrows.append(len(df))
        b=df['bid'].astype(float).values; a=df['ask'].astype(float).values
        nan_cnt += int(np.isnan(b).sum()+np.isnan(a).sum())
        locked += int(((a-b)==0).sum())            # bid==ask exactly
        crossed += int((a<b).sum())                  # ask<bid = crossed/bad
        zerobid += int((b==0).sum())
        zeroask += int((a==0).sum())
        mid=(a+b)/2; rel=np.where(mid>0,(a-b)/mid,np.nan)
        widequote += int(np.nansum(rel>0.5))         # >50% rel spread = junk
        spreads_pctl.extend(rel[~np.isnan(rel)].tolist())
    sp=np.array(spreads_pctl) if spreads_pctl else np.array([np.nan])
    print(f"  [{ticker} {kind}] files={len(files)} empty={empties} medRows={int(np.median(nrows)) if nrows else 0} "
          f"locked(bid=ask)={locked} crossed(ask<bid)={crossed} zeroBid={zerobid} zeroAsk={zeroask} "
          f"wideQuote(>50%)={widequote} NaN={nan_cnt}")
    print(f"      rel-spread pctl: p50={np.nanpercentile(sp,50):.3f} p90={np.nanpercentile(sp,90):.3f} p99={np.nanpercentile(sp,99):.3f}")
    return set(days)

print("=== Missing-day audit vs CBOE trading calendar (2025-01 .. 2026-06-17) ===")
tds = trading_days_set()
for tk in ['SPY','QQQ']:
    have = set(int(os.path.basename(f).split('_')[-1].split('.')[0])
               for f in glob.glob(os.path.join(CACHE,f'opt0dte_{tk}_2025*.parquet'))+
                        glob.glob(os.path.join(CACHE,f'opt0dte_{tk}_2026*.parquet')))
    missing = sorted(tds - have)
    print(f"  {tk} puts: calendar={len(tds)} have={len(have)} missing={len(missing)}")
    if missing: print(f"     missing days: {missing[:20]}{'...' if len(missing)>20 else ''}")

print("\n=== Bid/ask cleanliness (2025-2026) ===")
for tk in ['SPY','QQQ']:
    audit(tk,'PUT','opt0dte')
    audit(tk,'CALL','opt0dteC')

print("\n=== Half-day / short-session check: row counts unusually low (possible early close or thin snapshot) ===")
for tk in ['SPY']:
    for prefix in ['opt0dte']:
        files=sorted(glob.glob(os.path.join(CACHE,f'{prefix}_{tk}_2025*.parquet'))+
                     glob.glob(os.path.join(CACHE,f'{prefix}_{tk}_2026*.parquet')))
        rows=[(int(os.path.basename(f).split('_')[-1].split('.')[0]), len(pd.read_parquet(f))) for f in files]
        rows=[r for r in rows if r[1]>0]
        arr=np.array([r[1] for r in rows]); med=np.median(arr)
        thin=[r for r in rows if r[1] < med*0.4]
        print(f"  {tk} {prefix}: medRows={int(med)}, thin-snapshot days(<40% med): {thin[:15]}")
