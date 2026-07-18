# Full 13-ticker, both-direction trend-following-via-bought-options backtest.
# Option prices: ThetaData EOD greeks (REAL bid/ask). Trend signal: Polygon daily (200d SMA).
# Buy calls when underlying>200d, buy puts when <200d. Ride to trend-break/roll. ITM/ATM/OTM.
# Fills: BUY at ask, SELL at bid (real spread, no modeling). ~1/7 book sizing.
import os, sys, json, urllib.request
from datetime import date, datetime, timedelta
sys.path.insert(0, os.path.join('ml','experiments','confluence'))
import pandas as pd
from thetadata import ThetaClient

PKEY = os.environ['POLYGON_API_KEY']
CACHE = os.path.join(os.environ['TEMP'], 'thetacache'); os.makedirs(CACHE, exist_ok=True)
UNIV = ['SPY','QQQ','IWM','XLK','XLF','XLE','XLV','AAPL','MSFT','META','GOOGL','AMZN','TSLA']
client = ThetaClient(dataframe_type="pandas")

def iso(ms): return datetime.utcfromtimestamp(ms/1000).strftime('%Y-%m-%d')
def poly_daily(sym):
    url=f"https://api.polygon.io/v2/aggs/ticker/{sym}/range/1/day/2023-06-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey={PKEY}"
    r=json.load(urllib.request.urlopen(url)); return [(iso(x['t']), x['c']) for x in r.get('results',[])]
def sma(cl,i,p):
    if i<p-1: return None
    return sum(cl[i-p+1:i+1])/p

def greeks(sym, ymd, max_dte=170):
    fp=os.path.join(CACHE,f"g_{sym}_{ymd}.parquet")
    if os.path.exists(fp):
        try: return pd.read_parquet(fp)
        except: pass
    d=date(int(str(ymd)[:4]),int(str(ymd)[4:6]),int(str(ymd)[6:8]))
    try:
        g=client.option_history_greeks_eod(symbol=sym, expiration='*', start_date=d, end_date=d, max_dte=max_dte)
    except Exception as e:
        g=None
    if g is None or len(g)==0:
        pd.DataFrame(columns=['exp','strike','right','bid','ask','up']).to_parquet(fp); return pd.read_parquet(fp)
    g=g.copy()
    g['exp']=pd.to_datetime(g['expiration']).dt.strftime('%Y%m%d').astype(int)
    g['right']=g['right'].astype(str).str.upper().str[0]
    out=g[['exp','strike','right','bid','ask','underlying_price']].rename(columns={'underlying_price':'up'})
    out=out.astype({'exp':int,'strike':float,'bid':float,'ask':float,'up':float})
    out.to_parquet(fp); return out

MULT={'C':{'ITM':0.93,'ATM':1.00,'OTM':1.07},'P':{'ITM':1.07,'ATM':1.00,'OTM':0.93}}
def ymd(d): return int(d.replace('-',''))

# preload underlyings
U={}
for s in UNIV:
    b=poly_daily(s); U[s]=b
    print(f"loaded {s}: {len(b)} days", flush=True)

trades=[]  # dict: sym,dir,entryD,exitD,mon,ret
for s in UNIV:
    b=U[s]; ds=[x[0] for x in b]; cl=[x[1] for x in b]
    s200=[sma(cl,i,200) for i in range(len(cl))]
    i=0
    while i<len(b)-1:
        if ds[i]<'2024-07-15' or s200[i] is None or i%21!=0:
            i+=1; continue
        typ='C' if cl[i]>s200[i] else 'P'
        entryD=ds[i]; spot=cl[i]
        gE=greeks(s, ymd(entryD))
        if len(gE)==0: i+=1; continue
        # choose expiry ~105 DTE from those available for this right
        gr=gE[gE['right']==typ]
        if len(gr)==0: i+=1; continue
        exps=sorted(gr['exp'].unique())
        tgt=int((datetime.strptime(entryD,'%Y-%m-%d')+timedelta(days=105)).strftime('%Y%m%d'))
        exp=min(exps, key=lambda e:abs(e-tgt))
        # exit day from underlying trend
        j=i+1
        while j<len(b):
            broke = cl[j]<s200[j] if typ=='C' else cl[j]>s200[j]
            dte=(datetime.strptime(str(exp),'%Y%m%d')-datetime.strptime(ds[j],'%Y-%m-%d')).days
            if broke or dte<=21 or int(ds[j].replace('-',''))>=exp: break
            j+=1
        exitD=ds[min(j,len(b)-1)]
        gX=greeks(s, ymd(exitD))
        chainX = gX[(gX['right']==typ)&(gX['exp']==exp)] if len(gX) else gX
        sub=gr[gr['exp']==exp]
        strikes=sorted(sub['strike'].unique())
        if not strikes: i=max(j,i+1); continue
        for mon in ['ITM','ATM','OTM']:
            k=min(strikes, key=lambda x:abs(x-spot*MULT[typ][mon]))
            er=sub[sub['strike']==k]
            xr=chainX[chainX['strike']==k] if len(chainX) else chainX
            if len(er)==0 or len(xr)==0: continue
            ask=float(er['ask'].iloc[0]); bid=float(xr['bid'].iloc[0])
            if ask<=0.05: continue
            ret=bid/ask-1.0   # buy at ask, sell at bid — real spread baked in
            trades.append({'sym':s,'dir':typ,'entryD':entryD,'exitD':exitD,'mon':mon,'k':k,'ask':ask,'bid':bid,'ret':ret})
        i=max(j,i+1)
    print(f"  {s}: cumulative trades {len(trades)}", flush=True)

df=pd.DataFrame(trades)
df.to_parquet(os.path.join(CACHE,'theta_trades.parquet'))
print(f"\nTotal option trades: {len(df)}  (calls {sum(df['dir']=='C')}, puts {sum(df['dir']=='P')})")

def summ(sub,label):
    if len(sub)==0: print(f"{label}: none"); return
    r=sorted(sub['ret'].values*100)
    n=len(r); win=100*sum(1 for x in r if x>0)/n; avg=sum(r)/n; med=r[n//2]
    zeros=100*sum(1 for x in r if x<=-90)/n
    # 1/7-sized book compounding by exit date
    seq=sub.sort_values('exitD'); eq=1.0; peak=1.0; mdd=0.0
    for rr in seq['ret'].values:
        eq*= (1+rr/7); peak=max(peak,eq); mdd=min(mdd,eq/peak-1)
    print(f"{label:20s} n={n:4d}  win={win:3.0f}%  avg={avg:6.1f}%  med={med:6.1f}%  best={r[-1]:6.0f}%  worst={r[0]:5.0f}%  -90%rate={zeros:3.0f}%  book x{eq:4.2f}  maxDD={mdd*100:4.0f}%")

print("\n=== ALL TRADES (calls in uptrend + puts in downtrend) ===")
for mon in ['ITM','ATM','OTM']: summ(df[df['mon']==mon], f"{mon}")
print("\n=== CALLS ONLY (uptrend) ===")
for mon in ['ITM','ATM','OTM']: summ(df[(df['mon']==mon)&(df['dir']=='C')], f"{mon} call")
print("\n=== PUTS ONLY (downtrend) ===")
for mon in ['ITM','ATM','OTM']: summ(df[(df['mon']==mon)&(df['dir']=='P')], f"{mon} put")
print("\nReal bid/ask fills (buy ask, sell bid). ~2yr window (mostly bull -> few puts). 1/7 book sizing. Pilot read, not full-cycle certification.")
