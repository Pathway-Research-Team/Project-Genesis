# NSE-0008 first slice: does SPY option-implied vol systematically exceed subsequent realized vol?
# (the variance risk premium). ThetaData ATM ~30DTE IV vs forward 21d realized vol.
import os, sys, json, urllib.request, statistics
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join('ml','experiments','confluence'))
import theta_client as TC
PKEY=os.environ['POLYGON_API_KEY']

u=f"https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2024-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey={PKEY}"
R=json.load(urllib.request.urlopen(u))['results']
D=[datetime.utcfromtimestamp(x['t']/1000).strftime('%Y-%m-%d') for x in R]; C=[x['c'] for x in R]
idx={d:i for i,d in enumerate(D)}; ret=[0]+[C[i]/C[i-1]-1 for i in range(1,len(C))]

# monthly sample dates (15th), snapped to next trading day
samples=[]
y,m=2024,8
while (y,m)<=(2026,5):
    tgt=f"{y}-{m:02d}-15"
    cand=[d for d in D if d>=tgt]
    if cand: samples.append(cand[0])
    m+=1
    if m>12: m=1;y+=1

print("date        IV(30d)  RV_fwd21  VRP     spot")
rows=[]
for sd in samples:
    try:
        ch=TC.chain_eod('SPY', int(sd.replace('-','')), max_dte=45, use_cache=True)
    except Exception as e:
        continue
    if ch is None or len(ch)==0: continue
    spot=TC.spot_from_chain(ch)
    ch=ch[ch['iv']>0.01].copy()
    if len(ch)==0: continue
    tgt=int((datetime.strptime(sd,'%Y-%m-%d')+timedelta(days=30)).strftime('%Y%m%d'))
    exps=sorted(ch['exp'].unique(), key=lambda e:abs(int(e)-tgt))
    exp=exps[0]
    sub=ch[ch['exp']==exp].copy(); sub['dist']=(sub['strike']-spot).abs()
    atm=sub.sort_values('dist').head(2)  # nearest-strike call+put
    iv=float(atm['iv'].mean())
    i=idx.get(sd)
    if i is None or i+21>=len(ret): continue
    rv=statistics.pstdev(ret[i+1:i+22])*(252**0.5)
    rows.append((sd,iv,rv,iv-rv))
    print(f"{sd}  {iv:6.3f}   {rv:6.3f}   {iv-rv:+6.3f}  {spot:.1f}")

if rows:
    vrp=[r[3] for r in rows]
    print(f"\n=== VRP SUMMARY (n={len(rows)}, ~2yr monthly) ===")
    print(f"mean IV {sum(r[1] for r in rows)/len(rows):.3f} | mean RV_fwd {sum(r[2] for r in rows)/len(rows):.3f} | mean VRP {sum(vrp)/len(vrp):+.3f}")
    print(f"VRP positive {sum(1 for v in vrp if v>0)}/{len(vrp)} months | median VRP {statistics.median(vrp):+.3f}")
    print("Interpretation: mean VRP>0 and mostly-positive => implied systematically richer than realized = a harvestable variance premium (before costs). Negative months = vol spikes (seller pain).")
else:
    print("No rows — ThetaData depth/access issue for this window.")
