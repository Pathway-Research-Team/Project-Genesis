# NSE-0008 Phase 1A REPAIR + long-history bridge. Real SPX (Yahoo ^GSPC) realized; VIX (FRED) 1990+.
import os, sys, math, json, urllib.request, statistics
from datetime import datetime, timedelta, date
sys.path.insert(0, os.path.join('ml','experiments','confluence'))
import theta_client as TC
T_DIR="C:/Users/thoma/AppData/Local/Temp"; RATE=0.045; PKEY=os.environ['POLYGON_API_KEY']

def load_csv(fp, dcol=0, vcol=1):
    d={}
    for i,ln in enumerate(open(fp)):
        if i==0: continue
        p=ln.strip().split(',')
        if len(p)<=max(dcol,vcol) or p[vcol] in('','.'): continue
        try: d[p[dcol]]=float(p[vcol])
        except: pass
    return d
SPX=load_csv(f"{T_DIR}/spx_gspc.csv"); VIX=load_csv(f"{T_DIR}/vixcls.csv")
spxd=sorted(SPX); vixd=sorted(VIX)
print(f"SPX(^GSPC) {len(SPX)} days {spxd[0]}..{spxd[-1]} | VIX(FRED) {len(VIX)} days {vixd[0]}..{vixd[-1]}")
# SPY for proxy comparison (Polygon)
try:
    u=f"https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2019-11-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey={PKEY}"
    R=json.load(urllib.request.urlopen(u))['results']; SPY={datetime.utcfromtimestamp(x['t']/1000).strftime('%Y-%m-%d'):x['c']*10 for x in R}
except: SPY={}

# --- model-free engine (validated v1a.0.1) ---
def forward(both,C,P,T,r): b=min(both,key=lambda k:abs(C[k]-P[k])); return b+math.exp(r*T)*(C[b]-P[b]),b
def trim(desc,pr):
    out=[];z=0
    for k in desc:
        q=pr.get(k)
        if q is None or q<=0:
            z+=1
            if z>=2:break
            continue
        z=0;out.append(k)
    return out
def mf_var(Cmid,Pmid,T,r):
    both=sorted(set(Cmid)&set(Pmid))
    if len(both)<3:return None
    strikes=sorted(set(Cmid)|set(Pmid)); F,_=forward(both,Cmid,Pmid,T,r)
    below=[k for k in strikes if k<F]
    if not below:return None
    K0=max(below)
    used=sorted(set(trim(sorted([k for k in strikes if k<=K0],reverse=True),Pmid))|set(trim(sorted([k for k in strikes if k>=K0]),Cmid)))
    if len(used)<5:return None
    ct=0.0
    for i,K in enumerate(used):
        dK=used[1]-used[0] if i==0 else used[-1]-used[-2] if i==len(used)-1 else (used[i+1]-used[i-1])/2
        Q=Pmid.get(K) if K<K0 else Cmid.get(K) if K>K0 else (Cmid.get(K,0)+Pmid.get(K,0))/2
        if Q and Q>0: ct+=(dK/(K*K))*math.exp(r*T)*Q
    return (2/T)*ct-(1/T)*((F/K0-1)**2)

# --- Wilson interval + unit test ---
def wilson(k,n,z=1.96):
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z/d*math.sqrt(p*(1-p)/n+z*z/(4*n*n)); return c-h,c+h
wl,wh=wilson(33,39); assert abs(wl-0.7026)<0.002 and abs(wh-0.9275)<0.002, f"wilson unit test FAIL {wl},{wh}"
print(f"Wilson unit test PASS: 33/39 -> [{wl*100:.1f}%, {wh*100:.1f}%] (was wrongly 73-96%)")

def rvar(px, d0, d1):
    win=[x for x in sorted(px) if d0<=x<=d1]
    if len(win)<5: return None,None
    rs=[math.log(px[win[i]]/px[win[i-1]]) for i in range(1,len(win))]
    days=(datetime.fromisoformat(win[-1])-datetime.fromisoformat(win[0])).days
    return ((365.0/days)*sum(r*r for r in rs),rs) if days>0 else (None,None)
def third_wed(y,m):
    d=date(y,m,1)
    while True:
        if d.weekday()==2 and (d.day-1)//7==2: return d.isoformat()
        d+=timedelta(days=1)

# ---------------- REPAIR: recompute 39 obs with real SPX ----------------
obs=[third_wed(y,m) for y in range(2020,2027) for m in range(1,13) if (y,m)<=(2026,6)]
rows=[]
for od in obs:
    if od not in SPX:
        c=[x for x in spxd if x>=od]; od=c[0] if c else None
    if od is None: continue
    try: ch=TC.chain_eod('SPXW', int(od.replace('-','')), max_dte=40, use_cache=True)
    except: continue
    if ch is None or len(ch)==0: continue
    exps=sorted(set(int(e) for e in ch['exp'])); best=None
    for e in exps:
        dte=(datetime.strptime(str(e),'%Y%m%d').date()-datetime.fromisoformat(od).date()).days
        if 28<=dte<=35 and (best is None or abs(dte-30)<abs(best[1]-30)): best=(e,dte,datetime.strptime(str(e),'%Y%m%d').date().isoformat())
    if best is None: continue
    exp,dte,ed=best; sub=ch[ch['exp']==exp]
    def clean(sd):
        d={}
        for _,r in sub[sub['right']==sd].iterrows():
            b,a=float(r['bid']),float(r['ask'])
            if a<=0 or b<0 or b>a: continue
            mid=(a+b)/2
            if mid<=0 or (a-b)/mid>0.6: continue
            d[float(r['strike'])]=mid
        return d
    iv=mf_var(clean('C'),clean('P'),dte/365.0,RATE)
    if not iv or iv<=0: continue
    rv_spx,_=rvar(SPX,od,ed); rv_spy,_=rvar(SPY,od,ed) if SPY else (None,None)
    if rv_spx is None: continue
    rows.append({'od':od,'exp':ed,'dte':dte,'iv':iv,'rv':rv_spx,'rv_spy':rv_spy})
# non-overlap
incl=[];le=None
for r in sorted(rows,key=lambda x:x['od']):
    if le is None or r['od']>le: incl.append(r); le=r['exp']
prem=[r['iv']-r['rv'] for r in incl]; premv=[math.sqrt(r['iv'])-math.sqrt(r['rv']) for r in incl]
print(f"\n=== REPAIR: SPXW near-30d, non-overlapping, REAL SPX realized (n={len(incl)}) ===")
pos=sum(1 for x in prem if x>0); wl,wh=wilson(pos,len(incl))
print(f"VARIANCE units: mean {sum(prem)/len(prem):+.5f} median {statistics.median(prem):+.5f} sd {statistics.pstdev(prem):.4f} cumulative {sum(prem):+.4f} | positive {pos}/{len(incl)} Wilson[{wl*100:.0f},{wh*100:.0f}]%")
print(f"VOL-pt units:  mean {sum(premv)/len(premv)*100:+.2f} median {statistics.median(premv)*100:+.2f} vol-pts | positive {pos}/{len(incl)}")
# SPX vs SPY proxy per-obs comparison (summary)
both=[r for r in incl if r['rv_spy']]
if both:
    diffs=[r['rv']-r['rv_spy'] for r in both]; signflip=sum(1 for r in both if (r['iv']-r['rv']>0)!=(r['iv']-r['rv_spy']>0))
    print(f"SPX-vs-SPYproxy realized: mean abs diff {sum(abs(d) for d in diffs)/len(diffs):.5f} | premium sign changed on {signflip}/{len(both)} obs")
srt=sorted(incl,key=lambda r:r['iv']-r['rv'])
print("WORST5:", [f"{r['od']} {r['iv']-r['rv']:+.4f}(IV{math.sqrt(r['iv']):.2f}/RV{math.sqrt(r['rv']):.2f})" for r in srt[:5]])
print("BEST5: ", [f"{r['od']} {r['iv']-r['rv']:+.4f}" for r in srt[-5:]])
for e0,e1,nm in [(2020,2021,'2020-21'),(2022,2023,'2022-23'),(2024,2026,'2024-26')]:
    s=[r['iv']-r['rv'] for r in incl if e0<=int(r['od'][:4])<=e1]
    if s: print(f"  era {nm}: mean {sum(s)/len(s):+.5f} n{len(s)}")
w=srt[0]; posavg=sum(x for x in prem if x>0)/max(1,pos)
print(f"  worst obs {w['od']} consumes {abs(w['iv']-w['rv'])/posavg:.0f} avg positive months | excl 1 worst mean {sum(sorted(prem)[1:])/(len(prem)-1):+.5f}")

# ---------------- COVID reconciliation (2020-02-19) ----------------
cov=[r for r in incl if r['od'].startswith('2020-02')]
if cov:
    r=cov[0]; rv_spx,rs=rvar(SPX,r['od'],r['exp'])
    print(f"\n=== COVID RECONCILIATION {r['od']} -> {r['exp']} (DTE {r['dte']}) ===")
    print(f"  strip implied variance {r['iv']:.4f} (IV {math.sqrt(r['iv'])*100:.1f}%) | realized variance {rv_spx:.4f} (RV {math.sqrt(rv_spx)*100:.1f}%) | premium {r['iv']-rv_spx:+.4f}")
    # independent realized recompute (explicit) + tolerance check
    win=[x for x in spxd if r['od']<=x<=r['exp']]; man=(365.0/(datetime.fromisoformat(win[-1])-datetime.fromisoformat(win[0])).days)*sum(math.log(SPX[win[i]]/SPX[win[i-1]])**2 for i in range(1,len(win)))
    print(f"  independent realized recompute {man:.4f} -> reconciles: {abs(man-rv_spx)<1e-9} | {len(win)} closes, SPX {SPX[win[0]]:.0f}->{SPX[win[-1]]:.0f} ({(SPX[win[-1]]/SPX[win[0]]-1)*100:.0f}%)")

# ---------------- BRIDGE: strip vs VIX over same dates ----------------
bridge=[]
for r in incl:
    vd=[x for x in vixd if x<=r['od']]
    if not vd: continue
    vv=(VIX[vd[-1]]/100)**2
    bridge.append((r['od'],r['iv'],vv,r['rv']))
if bridge:
    si=[b[1] for b in bridge]; vi=[b[2] for b in bridge]
    mi=sum(si)/len(si); mv=sum(vi)/len(vi)
    cov_=sum((si[i]-mi)*(vi[i]-mv) for i in range(len(si))); ds=math.sqrt(sum((x-mi)**2 for x in si)*sum((x-mv)**2 for x in vi))
    signagree=sum(1 for b in bridge if (b[1]-b[3]>0)==(b[2]-b[3]>0))
    print(f"\n=== BRIDGE strip-IV vs VIX^2 over {len(bridge)} dates ===")
    print(f"  corr(strip_iv, vix^2) {cov_/ds:.3f} | mean strip {mi:.4f} vs VIX^2 {mv:.4f} | premium-sign agreement {signagree}/{len(bridge)}")

# ---------------- LONG-HISTORY VIX-based premium 1990+ ----------------
print(f"\n=== LONG-HISTORY VIX-based variance premium (1990+), monthly non-overlapping ===")
cand=[third_wed(y,m) for y in range(1990,2027) for m in range(1,13) if (y,m)<=(2026,6)]
lh=[]
for od in cand:
    vd=[x for x in vixd if x<=od]
    if not vd: continue
    od2=[x for x in spxd if x>=od]
    if not od2: continue
    od2=od2[0]; iv=(VIX[vd[-1]]/100)**2
    ed=(datetime.fromisoformat(od2)+timedelta(days=30)).isoformat()[:10]
    rv,_=rvar(SPX,od2,ed)
    if rv is None: continue
    lh.append({'od':od2,'end':ed,'iv':iv,'rv':rv})
li=[];le=None
for r in sorted(lh,key=lambda x:x['od']):
    if le is None or r['od']>le: li.append(r); le=r['end']
lp=[r['iv']-r['rv'] for r in li]
posL=sum(1 for x in lp if x>0); wl,wh=wilson(posL,len(li))
def pc(a,p): s=sorted(a); return s[min(len(s)-1,int(p*len(s)))]
print(f"n={len(li)} (non-overlap, 1990-2026) | mean {sum(lp)/len(lp):+.5f} median {statistics.median(lp):+.5f} sd {statistics.pstdev(lp):.4f} cumulative {sum(lp):+.4f}")
print(f"positive {posL}/{len(li)} ({100*posL/len(li):.0f}%) Wilson[{wl*100:.0f},{wh*100:.0f}]% | p5 {pc(lp,.05):+.4f} p25 {pc(lp,.25):+.4f} p75 {pc(lp,.75):+.4f} p95 {pc(lp,.95):+.4f}")
sl=sorted(li,key=lambda r:r['iv']-r['rv'])
print("WORST10:", [f"{r['od']} {r['iv']-r['rv']:+.3f}" for r in sl[:10]])
for e0,e1,nm in [(1990,2003,'1990-03'),(2004,2013,'2004-13'),(2014,2026,'2014-26')]:
    s=[r['iv']-r['rv'] for r in li if e0<=int(r['od'][:4])<=e1]
    if s: print(f"  era {nm}: mean {sum(s)/len(s):+.5f} median {statistics.median(s):+.5f} cum {sum(s):+.4f} n{len(s)}")
for c0,c1,nm in [('2000-01','2002-12','dotcom'),('2008-01','2009-06','GFC'),('2011-07','2011-12','2011'),('2018-10','2018-12','2018Q4'),('2020-01','2020-06','COVID'),('2022-01','2022-12','2022')]:
    s=[r['iv']-r['rv'] for r in li if c0<=r['od'][:7]<=c1]
    if s: print(f"  crisis {nm}: mean {sum(s)/len(s):+.4f} n{len(s)}")
# block bootstrap mean CI (seeded)
def lcg(seed):
    s=[seed]
    def f(): s[0]=(1103515245*s[0]+12345)&0x7fffffff; return s[0]/0x7fffffff
    return f
def bootmean(a,reps=2000,L=3,seed=19900101):
    rng=lcg(seed);n=len(a);o=[]
    for _ in range(reps):
        b=[]
        while len(b)<n:
            st=int(rng()*(n-L)); b+= a[st:st+L]
        o.append(sum(b[:n])/n)
    o.sort(); return o[int(.025*reps)],o[int(.975*reps)]
lo,hi=bootmean(lp); print(f"  long-hist mean 95% block-bootstrap CI [{lo:+.5f},{hi:+.5f}] {'>0' if lo>0 else 'spans 0'}")
print(f"  excl 1/3/5/10 worst means:", [f"{sum(sorted(lp)[k:])/(len(lp)-k):+.5f}" for k in [1,3,5,10]])
print("\nNOTE: daily close-to-close SPX variance is an internally-consistent proxy, NOT high-frequency integrated RV; not exact variance-swap replication. VIX=constant-30d interpolated; strip=exact matched-maturity (not identical).")
