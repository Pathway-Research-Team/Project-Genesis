# NSE-0008 Phase 1A.5 — current-era & measurement gate. Bridge diagnostics, per-era inference,
# structural break, calendar robustness, HF-RV calibration (SPY sensitivity), premium budget.
import os, sys, math, json, urllib.request, statistics
from datetime import datetime, timedelta, date
sys.path.insert(0, os.path.join('ml','experiments','confluence'))
import theta_client as TC
T_DIR="C:/Users/thoma/AppData/Local/Temp"; RATE=0.045; PKEY=os.environ['POLYGON_API_KEY']
def load_csv(fp,dc=0,vc=1):
    d={}
    for i,ln in enumerate(open(fp)):
        if i==0: continue
        p=ln.strip().split(',')
        if len(p)<=max(dc,vc) or p[vc] in('','.'): continue
        try: d[p[dc]]=float(p[vc])
        except: pass
    return d
SPX=load_csv(f"{T_DIR}/spx_gspc.csv"); VIX=load_csv(f"{T_DIR}/vixcls.csv")
spxd=sorted(SPX); vixd=sorted(VIX)
def rvar(px,d0,d1):
    w=[x for x in sorted(px) if d0<=x<=d1]
    if len(w)<5: return None
    rs=[math.log(px[w[i]]/px[w[i-1]]) for i in range(1,len(w))]
    days=(datetime.fromisoformat(w[-1])-datetime.fromisoformat(w[0])).days
    return (365.0/days)*sum(r*r for r in rs) if days>0 else None
def wilson(k,n,z=1.96):
    if n==0: return 0,0
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z/d*math.sqrt(p*(1-p)/n+z*z/(4*n*n)); return c-h,c+h
def lcg(seed):
    s=[seed]
    def f(): s[0]=(1103515245*s[0]+12345)&0x7fffffff; return s[0]/0x7fffffff
    return f
def bootmean(a,reps=3000,L=3,seed=1):
    rng=lcg(seed);n=len(a);o=[]
    for _ in range(reps):
        b=[]
        while len(b)<n:
            st=int(rng()*max(1,n-L)); b+=a[st:st+L]
        o.append(sum(b[:n])/n)
    o.sort(); return o[int(.025*reps)],o[int(.975*reps)]
def bootdiff(a,b,reps=3000,L=3,seed=7):
    ra=lcg(seed);rb=lcg(seed+99);o=[]
    def bs(x,rng):
        n=len(x);r=[]
        while len(r)<n:
            st=int(rng()*max(1,n-L)); r+=x[st:st+L]
        return sum(r[:n])/n
    for _ in range(reps): o.append(bs(a,ra)-bs(b,rb))
    o.sort(); return o[int(.025*reps)],o[int(.975*reps)]
def anchor_wed(y,m,which):
    d=date(y,m,1); w=[]
    while d.month==m:
        if d.weekday()==2: w.append(d.isoformat())
        d+=timedelta(days=1)
    return w[which] if which<len(w) else (w[-1] if w else None)
def month_end(y,m):
    d=date(y,m,28)
    while True:
        nd=d+timedelta(days=1)
        if nd.month!=m: return d.isoformat()
        d=nd
def series(anchor_fn, y0=1990, y1=2026):
    cand=[]
    for y in range(y0,y1+1):
        for m in range(1,13):
            if (y,m)>(2026,6): break
            a=anchor_fn(y,m)
            if a: cand.append(a)
    lh=[]
    for od in cand:
        vd=[x for x in vixd if x<=od]; od2=[x for x in spxd if x>=od]
        if not vd or not od2: continue
        od2=od2[0]; iv=(VIX[vd[-1]]/100)**2
        ed=(datetime.fromisoformat(od2)+timedelta(days=30)).isoformat()[:10]
        rv=rvar(SPX,od2,ed)
        if rv is None: continue
        lh.append({'od':od2,'end':ed,'iv':iv,'rv':rv,'p':iv-rv})
    incl=[];le=None
    for r in sorted(lh,key=lambda x:x['od']):
        if le is None or r['od']>le: incl.append(r); le=r['end']
    return incl
def report(incl,lbl):
    p=[r['p'] for r in incl]; n=len(p)
    if n<3: print(f"  {lbl}: n={n} (insufficient)"); return None
    pos=sum(1 for x in p if x>0); wl,wh=wilson(pos,n); lo,hi=bootmean(p,seed=hash(lbl)%99999)
    print(f"  {lbl}: n={n} mean {sum(p)/n:+.5f} CI[{lo:+.5f},{hi:+.5f}]{' >0' if lo>0 else ' spans0'} median {statistics.median(p):+.5f} cum {sum(p):+.4f} pos {pos}/{n}({100*pos/n:.0f}%) Wilson[{wl*100:.0f},{wh*100:.0f}]")
    return p

print("### PART B — PER-ERA INFERENCE (3rd-Wed primary, VIX-based) ###")
full=series(lambda y,m:anchor_wed(y,m,2))
periods={'1990-2003':(1990,2003),'2004-2013':(2004,2013),'2014-2026':(2014,2026),'2020-2026':(2020,2026)}
perp={}
for nm,(a,b) in periods.items():
    perp[nm]=report([r for r in full if a<=int(r['od'][:4])<=b], nm)

print("\n### PART C — STRUCTURAL-CHANGE TESTS ###")
p_1990_2013=[r['p'] for r in full if int(r['od'][:4])<=2013]
p_2014_2026=[r['p'] for r in full if int(r['od'][:4])>=2014]
p_1990_2019=[r['p'] for r in full if int(r['od'][:4])<=2019]
p_2020_2026=[r['p'] for r in full if int(r['od'][:4])>=2020]
lo,hi=bootdiff(p_2014_2026,p_1990_2013); print(f"  mean(2014-26)-mean(1990-2013) = {sum(p_2014_2026)/len(p_2014_2026)-sum(p_1990_2013)/len(p_1990_2013):+.5f} CI[{lo:+.5f},{hi:+.5f}]{' decline sig' if hi<0 else ' unresolved'}")
lo,hi=bootdiff(p_2020_2026,p_1990_2019); print(f"  mean(2020-26)-mean(1990-2019) = {sum(p_2020_2026)/len(p_2020_2026)-sum(p_1990_2019)/len(p_1990_2019):+.5f} CI[{lo:+.5f},{hi:+.5f}]{' decline sig' if hi<0 else ' unresolved'}")
# rolling 10yr mean & cumulative
yrs=sorted(set(int(r['od'][:4]) for r in full))
print("  rolling 10yr mean premium:", [f"{y0}-{y0+9}:{sum(r['p'] for r in full if y0<=int(r['od'][:4])<=y0+9)/max(1,len([r for r in full if y0<=int(r['od'][:4])<=y0+9])):+.4f}" for y0 in range(1990,2018,4)])

print("\n### PART D — CALENDAR-ANCHOR ROBUSTNESS ###")
for nm,fn in [('1st Wed',lambda y,m:anchor_wed(y,m,0)),('2nd Wed',lambda y,m:anchor_wed(y,m,1)),('3rd Wed(primary)',lambda y,m:anchor_wed(y,m,2)),('4th Wed',lambda y,m:anchor_wed(y,m,3)),('month-end',month_end)]:
    s=series(fn); report(s,nm)

print("\n### PART A — VIX-to-STRIP BRIDGE DIAGNOSTICS (2020-26, 39 strip obs) ###")
obs=[anchor_wed(y,m,2) for y in range(2020,2027) for m in range(1,13) if (y,m)<=(2026,6)]
# model-free engine (validated)
def forward(both,C,P,T,r): b=min(both,key=lambda k:abs(C[k]-P[k])); return b+math.exp(r*T)*(C[b]-P[b])
def trim(desc,pr):
    out=[];z=0
    for k in desc:
        q=pr.get(k)
        if q is None or q<=0:
            z+=1
            if z>=2: break
            continue
        z=0; out.append(k)
    return out
def mf(Cmid,Pmid,T,r):
    both=sorted(set(Cmid)&set(Pmid))
    if len(both)<3: return None
    st=sorted(set(Cmid)|set(Pmid)); F=forward(both,Cmid,Pmid,T,r)
    below=[k for k in st if k<F]
    if not below: return None
    K0=max(below); used=sorted(set(trim(sorted([k for k in st if k<=K0],reverse=True),Pmid))|set(trim(sorted([k for k in st if k>=K0]),Cmid)))
    if len(used)<5: return None
    ct=0.0
    for i,K in enumerate(used):
        dK=used[1]-used[0] if i==0 else used[-1]-used[-2] if i==len(used)-1 else (used[i+1]-used[i-1])/2
        Q=Pmid.get(K) if K<K0 else Cmid.get(K) if K>K0 else (Cmid.get(K,0)+Pmid.get(K,0))/2
        if Q and Q>0: ct+=(dK/(K*K))*math.exp(r*T)*Q
    return (2/T)*ct-(1/T)*((F/K0-1)**2)
br=[]
for od in obs:
    if od not in SPX:
        c=[x for x in spxd if x>=od]; od=c[0] if c else None
    if not od: continue
    try: ch=TC.chain_eod('SPXW',int(od.replace('-','')),max_dte=40,use_cache=True)
    except: continue
    if ch is None or len(ch)==0: continue
    exps=sorted(set(int(e) for e in ch['exp'])); best=None
    for e in exps:
        dte=(datetime.strptime(str(e),'%Y%m%d').date()-datetime.fromisoformat(od).date()).days
        if 28<=dte<=35 and (best is None or abs(dte-30)<abs(best[1]-30)): best=(e,dte)
    if not best: continue
    exp,dte=best; sub=ch[ch['exp']==exp]
    def cl(sd):
        d={}
        for _,r in sub[sub['right']==sd].iterrows():
            b,a=float(r['bid']),float(r['ask'])
            if a<=0 or b<0 or b>a: continue
            mid=(a+b)/2
            if mid>0 and (a-b)/mid<=0.6: d[float(r['strike'])]=mid
        return d
    iv=mf(cl('C'),cl('P'),dte/365.0,RATE)
    if not iv or iv<=0: continue
    vd=[x for x in vixd if x<=od]; vv=(VIX[vd[-1]]/100)**2 if vd else None
    if vv: br.append((od,iv,vv,dte))
if len(br)>5:
    S=[b[1] for b in br]; V=[b[2] for b in br]; n=len(S)
    mS=sum(S)/n; mV=sum(V)/n
    sxy=sum((V[i]-mV)*(S[i]-mS) for i in range(n)); sxx=sum((V[i]-mV)**2 for i in range(n))
    slope=sxy/sxx; icpt=mS-slope*mV; r2=sxy**2/(sxx*sum((s-mS)**2 for s in S))
    err=[S[i]-(icpt+slope*V[i]) for i in range(n)]
    rmse=math.sqrt(sum(e*e for e in err)/n); mae=sum(abs(e) for e in err)/n; maxe=max(abs(e) for e in err)
    corr=sxy/math.sqrt(sxx*sum((s-mS)**2 for s in S))
    print(f"  n={n} corr {corr:.4f} slope {slope:.3f} intercept {icpt:+.5f} R2 {r2:.4f} RMSE {rmse:.5f} MAE {mae:.5f} maxErr {maxe:.5f}")
    top5=sorted(range(n),key=lambda i:-S[i])[:5]
    print(f"  error on 5 largest implied-var obs: {[f'{br[i][0]}:{err[i]:+.4f}' for i in top5]}")
    print(f"  bridge class: {'Strong' if corr>0.99 and maxe<0.02 else 'Adequate (stress-biased: large-IV errors)' if corr>0.99 else 'Inadequate'}")

print("\n### PART E — HF-RV CALIBRATION (SPY 5-min sensitivity, recent) ###")
try:
    bars={}
    for yr in [2024,2025,2026]:
        u=f"https://api.polygon.io/v2/aggs/ticker/SPY/range/5/minute/{yr}-01-01/{yr}-12-31?adjusted=true&sort=asc&limit=50000&apiKey={PKEY}"
        for x in json.load(urllib.request.urlopen(u)).get('results',[]):
            t=datetime.utcfromtimestamp(x['t']/1000); bars[t.strftime('%Y-%m-%d %H:%M')]=x['c']
    # HF RV per 30d window vs daily RV, on the 2024-26 3rd-Wed obs
    keys=sorted(bars)
    def hf_rv(d0,d1):
        seg=[k for k in keys if d0<=k[:10]<=d1]
        if len(seg)<50: return None
        rs=[math.log(bars[seg[i]]/bars[seg[i-1]]) for i in range(1,len(seg)) if bars[seg[i-1]]>0]
        days=(datetime.fromisoformat(d1)-datetime.fromisoformat(d0)).days
        return (365.0/days)*sum(r*r for r in rs) if days>0 else None
    comp=[]
    for r in full:
        if r['od']<'2024-01-01': continue
        h=hf_rv(r['od'],r['end'])
        if h: comp.append((r['od'],r['rv'],h))
    if comp:
        dd=[c[1] for c in comp]; hh=[c[2] for c in comp]
        print(f"  n={len(comp)} | mean daily-RV {sum(dd)/len(dd):.4f} vs SPY 5min-HF-RV {sum(hh)/len(hh):.4f} | mean diff(HF-daily) {sum(hh[i]-dd[i] for i in range(len(hh)))/len(hh):+.5f}")
        print(f"  -> HF materially changes modern premium? {'YES' if abs(sum(hh)/len(hh)-sum(dd)/len(dd))>0.01 else 'NO (within ~1 var pt) — daily-RV is a fair modern proxy'} (SPY sensitivity, NOT SPX)")
    else: print("  no HF overlap computed")
except Exception as e:
    print(f"  HF pull failed: {type(e).__name__} {str(e)[:60]} (Part E partial)")

print("\n### PART F — PREMIUM-BUDGET FEASIBILITY SCREEN (modern era 2014-26) ###")
mod=[r for r in full if int(r['od'][:4])>=2014]
volpt=[math.sqrt(r['iv'])-math.sqrt(r['rv']) for r in mod]
mean_vp=sum(volpt)/len(volpt); med_vp=statistics.median(volpt)
# translate: ~30d ATM straddle value ~ IV*sqrt(T)*spot; edge fraction ~ volpt/IV
mean_iv=sum(math.sqrt(r['iv']) for r in mod)/len(mod)
print(f"  modern-era (2014-26) vol-point spread: mean {mean_vp*100:+.2f} median {med_vp*100:+.2f} vol-pts | mean IV {mean_iv*100:.1f}%")
print(f"  ~gross edge as % of ATM straddle premium: mean {100*mean_vp/mean_iv:.0f}% median {100*med_vp/mean_iv:.0f}%")
print(f"  Feasibility: a ~30d ATM straddle is ~{mean_iv*math.sqrt(1/12)*100:.1f}% of spot; gross edge ~{mean_vp*math.sqrt(1/12)*100:.2f}% of spot BEFORE wing cost, 2-leg bid/ask, fees, financing, tail reserve.")
print("  (This is a feasibility screen, NOT a structure P&L. Wing purchase + frictions typically consume most of a few-vol-point edge.)")
