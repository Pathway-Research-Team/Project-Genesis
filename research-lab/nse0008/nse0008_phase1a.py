# NSE-0008 Phase 1A — model-free implied variance engine + VALIDATION SUITE (gate),
# then SPXW near-30d matched-maturity, non-overlapping raw IV-minus-RV variance characterization.
# Engine v1a.0.1. Primary input = OTM option PRICES (mid). Vendor IV used only for diagnostics.
import os, sys, math, json, urllib.request, statistics
from datetime import datetime, timedelta, date
sys.path.insert(0, os.path.join('ml','experiments','confluence'))
RATE=0.045  # frozen discount rate (documented; ~30d discounting is ~0.004, negligible; sensitivity noted)

# ---------- Black-Scholes (for validation surface ONLY) ----------
def ncdf(x): return 0.5*(1+math.erf(x/math.sqrt(2)))
def bs(S,K,T,r,sig,cp):
    d1=(math.log(S/K)+(r+0.5*sig*sig)*T)/(sig*math.sqrt(T)); d2=d1-sig*math.sqrt(T)
    return S*ncdf(d1)-K*math.exp(-r*T)*ncdf(d2) if cp=='C' else K*math.exp(-r*T)*ncdf(-d2)-S*ncdf(-d1)

# ---------- Model-free implied variance (CBOE VIX methodology, single expiration) ----------
def forward(both, C, P, T, r):
    # F = K + e^{rT}(C-P) at strike minimizing |C-P| (over strikes present in BOTH)
    best=min(both, key=lambda k:abs(C[k]-P[k]))
    return best + math.exp(r*T)*(C[best]-P[best]), best
def zero_bid_trim(strikes_desc, price):  # stop after 2 consecutive zero/None bids (VIX rule)
    out=[]; zc=0
    for k in strikes_desc:
        q=price.get(k)
        if q is None or q<=0:
            zc+=1
            if zc>=2: break
            continue
        zc=0; out.append(k)
    return out
def mf_variance(strikes, Cmid, Pmid, T, r):
    both=sorted(set(Cmid)&set(Pmid))
    if len(both)<3: return None
    strikes=sorted(set(Cmid)|set(Pmid))
    F,_=forward(both,Cmid,Pmid,T,r)
    below=[k for k in strikes if k<F]
    if not below: return None
    K0=max(below)
    puts_desc=zero_bid_trim(sorted([k for k in strikes if k<=K0],reverse=True), Pmid)
    calls_asc=zero_bid_trim(sorted([k for k in strikes if k>=K0]), Cmid)
    used=sorted(set(puts_desc)|set(calls_asc))
    if len(used)<5: return None
    contrib=0.0
    for i,K in enumerate(used):
        if i==0: dK=used[1]-used[0]
        elif i==len(used)-1: dK=used[-1]-used[-2]
        else: dK=(used[i+1]-used[i-1])/2
        if K<K0: Q=Pmid.get(K)
        elif K>K0: Q=Cmid.get(K)
        else: Q=(Cmid.get(K,0)+Pmid.get(K,0))/2
        if Q is None or Q<=0: continue
        contrib+=(dK/(K*K))*math.exp(r*T)*Q
    var=(2/T)*contrib-(1/T)*((F/K0-1)**2)
    return var  # annualized variance

# ---------- VALIDATION SUITE (must pass before any data) ----------
def validate():
    res=[]
    # 1. flat-vol surface should recover ~sigma^2
    S=5000.0; T=30/365; sig=0.20
    strikes=[k for k in range(3000,7001,25)]
    F=S*math.exp(RATE*T)
    C={k:bs(S,k,T,RATE,sig,'C') for k in strikes}; P={k:bs(S,k,T,RATE,sig,'P') for k in strikes}
    v=mf_variance(strikes,C,P,T,RATE); rec=math.sqrt(v)
    res.append(('flat-surface recovers vol', abs(rec-sig)<0.006, f"recovered {rec:.4f} vs {sig}"))
    # 2. skewed surface (higher put vol) -> variance between put and call vol, finite & sane
    Cs={k:bs(S,k,T,RATE,0.18,'C') for k in strikes}; Ps={k:bs(S,k,T,RATE,0.24,'P') for k in strikes}
    vs=mf_variance(strikes,Cs,Ps,T,RATE); recs=math.sqrt(vs)
    res.append(('skewed surface in-range', 0.18<recs<0.26, f"recovered {recs:.4f} (expect ~0.20-0.24)"))
    # 3. missing strikes (drop every other) still ~recovers
    sp=strikes[::2]; v3=mf_variance(sp,{k:C[k] for k in sp},{k:P[k] for k in sp},T,RATE)
    res.append(('coarser grid ~stable', abs(math.sqrt(v3)-sig)<0.01, f"{math.sqrt(v3):.4f}"))
    # 4. zero-bid tail does not contaminate (inject zero bids in far tail)
    Pz=dict(P); [Pz.__setitem__(k,0.0) for k in strikes if k<3500]
    v4=mf_variance(strikes,C,Pz,T,RATE); res.append(('zero-bid tail trimmed', abs(math.sqrt(v4)-sig)<0.02, f"{math.sqrt(v4):.4f}"))
    # 5. deterministic repeat
    res.append(('deterministic', mf_variance(strikes,C,P,T,RATE)==v, 'repeat==first'))
    # 6. variance (not vol) interpolation sanity: doubling T halves annualized? no—annualized invariant under flat
    v6=mf_variance(strikes,{k:bs(S,k,60/365,RATE,sig,'C') for k in strikes},{k:bs(S,k,60/365,RATE,sig,'P') for k in strikes},60/365,RATE)
    res.append(('annualized invariant to T (flat)', abs(math.sqrt(v6)-sig)<0.006, f"{math.sqrt(v6):.4f}"))
    print("=== MODEL-FREE ENGINE VALIDATION (engine v1a.0.1) ===")
    ok=all(r[1] for r in res)
    for n,p,d in res: print(f"  {'PASS' if p else 'FAIL'}  {n}  ({d})")
    print(f"  -> {'VALIDATED' if ok else 'FAILED — STOP'}\n")
    return ok

if not validate():
    sys.exit("engine validation failed")

# ---------- DATA STUDY: SPXW near-30d matched-maturity, non-overlapping ----------
import theta_client as TC
PKEY=os.environ['POLYGON_API_KEY']
# SPX daily closes (realized variance). Try index I:SPX; fallback note.
def spx_daily():
    try:
        u=f"https://api.polygon.io/v2/aggs/ticker/I:SPX/range/1/day/2019-11-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey={PKEY}"
        R=json.load(urllib.request.urlopen(u)).get('results',[])
        if R: return {datetime.utcfromtimestamp(x['t']/1000).strftime('%Y-%m-%d'):x['c'] for x in R}, 'I:SPX'
    except Exception: pass
    u=f"https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2019-11-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey={PKEY}"
    R=json.load(urllib.request.urlopen(u)).get('results',[])
    return {datetime.utcfromtimestamp(x['t']/1000).strftime('%Y-%m-%d'):x['c']*10 for x in R}, 'SPYx10(proxy)'
SPX,src=spx_daily(); dts=sorted(SPX)
print(f"Realized-variance source: {src}, {len(dts)} days {dts[0]}..{dts[-1]}")

def third_wed(y,m):
    d=date(y,m,1); wc=0
    while True:
        if d.weekday()==2:
            wc+=1
            if wc==3: return d.isoformat()
        d+=timedelta(days=1)
def realized_var(d0,d1):
    win=[x for x in dts if d0<=x<=d1]
    if len(win)<5: return None
    rs=[math.log(SPX[win[i]]/SPX[win[i-1]]) for i in range(1,len(win))]
    days=(datetime.fromisoformat(win[-1])-datetime.fromisoformat(win[0])).days
    if days<=0: return None
    return (365.0/days)*sum(r*r for r in rs)

obs=[]
y,m=2020,1
while (y,m)<=(2026,6):
    obs.append(third_wed(y,m)); m+=1
    if m>12: m=1;y+=1

rows=[]
for od in obs:
    if od not in SPX:  # snap obs to a trading day
        cand=[x for x in dts if x>=od];
        if not cand: continue
        od=cand[0]
    try: ch=TC.chain_eod('SPXW', int(od.replace('-','')), max_dte=40, use_cache=True)
    except Exception: continue
    if ch is None or len(ch)==0: continue
    spot=TC.spot_from_chain(ch)
    # pick expiration with DTE in [28,35] nearest 30
    exps=sorted(set(int(e) for e in ch['exp']))
    best=None
    for e in exps:
        ed=datetime.strptime(str(e),'%Y%m%d').date(); dte=(ed-datetime.fromisoformat(od).date()).days
        if 28<=dte<=35 and (best is None or abs(dte-30)<abs(best[1]-30)): best=(e,dte,ed.isoformat())
    if best is None: rows.append({'od':od,'skip':'no maturity in [28,35]'}); continue
    exp,dte,ed=best
    sub=ch[(ch['exp']==exp)]
    # quote-quality: bid>=0, ask>0, ask>=bid, mid>0, width tol 60%
    def clean(side):
        d={}
        for _,r in sub[sub['right']==side].iterrows():
            b,a=float(r['bid']),float(r['ask'])
            if a<=0 or b<0 or b>a: continue
            mid=(a+b)/2
            if mid<=0: continue
            if (a-b)/mid>0.6: continue
            d[float(r['strike'])]=mid
        return d
    Cmid=clean('C'); Pmid=clean('P')
    strikes=sorted(set(Cmid)&set(Pmid) | set(Cmid) | set(Pmid))
    strikes=[k for k in strikes if k in Cmid or k in Pmid]
    T=dte/365.0
    iv_var=mf_variance([k for k in strikes if k in Cmid and k in Pmid or k in Cmid or k in Pmid], Cmid, Pmid, T, RATE)
    if iv_var is None or iv_var<=0: rows.append({'od':od,'skip':'strip build failed'}); continue
    rv=realized_var(od,ed)
    if rv is None: rows.append({'od':od,'skip':'no realized window'}); continue
    rows.append({'od':od,'exp':ed,'dte':dte,'iv_var':iv_var,'rv':rv,'iv':math.sqrt(iv_var),'rv_vol':math.sqrt(rv),
                 'nstrikes':len(strikes),'spot':spot})

# non-overlap sequential inclusion
valid=[r for r in rows if 'iv_var' in r]
incl=[]; last_end=None
for r in sorted(valid,key=lambda x:x['od']):
    if last_end is None or r['od']>last_end:
        incl.append(r); last_end=r['exp']
skipped_overlap=len(valid)-len(incl)

print(f"\n=== PHASE 1A PRIMARY — SPXW near-30d matched-maturity, NON-OVERLAPPING ===")
print(f"candidate months {len(obs)} | valid obs {len(valid)} | included(non-overlap) {len(incl)} | overlap-skipped {skipped_overlap} | quality/maturity-skipped {len(rows)-len(valid)}")
prem=[r['iv_var']-r['rv'] for r in incl]           # variance units
premv=[r['iv']-r['rv_vol'] for r in incl]          # vol-point units
def pct(a,p): s=sorted(a); return s[min(len(s)-1,int(p*len(s)))]
def summ(a,lbl,unit):
    n=len(a); m=sum(a)/n; med=statistics.median(a); sd=statistics.pstdev(a)
    pos=sum(1 for x in a if x>0); wlo=(pos/n - 1.96*math.sqrt(pos/n*(1-pos/n)/n)); whi=(pos/n + 1.96*math.sqrt(pos/n*(1-pos/n)/n))
    print(f"\n{lbl} ({unit}, n={n})")
    print(f"  mean {m:.5f} median {med:.5f} sd {sd:.5f} min {min(a):.5f} max {max(a):.5f}")
    print(f"  pctiles p1 {pct(a,.01):.4f} p5 {pct(a,.05):.4f} p10 {pct(a,.1):.4f} p25 {pct(a,.25):.4f} p75 {pct(a,.75):.4f} p90 {pct(a,.9):.4f} p95 {pct(a,.95):.4f} p99 {pct(a,.99):.4f}")
    print(f"  positive {pos}/{n} ({100*pos/n:.0f}%) Wilson95 [{100*wlo:.0f}%,{100*whi:.0f}%]")
summ(prem,'VARIANCE-UNIT premium (IV_var - RV_var)','ann var')
summ(premv,'VOLATILITY-POINT spread (IV_vol - RV_vol)','ann vol pts')
# block bootstrap CI for mean (variance units), seed fixed
def block_boot(a,reps=2000,L=3,seed=20260718):
    rng=random_lcg(seed); n=len(a); out=[]
    for _ in range(reps):
        b=[];
        while len(b)<n:
            st=int(rng()* (n-L if n>L else 1));
            for k in range(L):
                if st+k<n: b.append(a[st+k])
        out.append(sum(b[:n])/n)
    out.sort(); return out[int(.025*reps)],out[int(.975*reps)]
def random_lcg(seed):
    s=[seed]
    def f():
        s[0]=(1103515245*s[0]+12345)&0x7fffffff; return s[0]/0x7fffffff
    return f
lo,hi=block_boot(prem)
print(f"\n  mean variance-premium block-bootstrap 95% CI [{lo:.5f}, {hi:.5f}]  {'>0' if lo>0 else 'spans 0'}")
# serial correlation (lag-1)
if len(prem)>3:
    m=sum(prem)/len(prem); num=sum((prem[i]-m)*(prem[i-1]-m) for i in range(1,len(prem))); den=sum((x-m)**2 for x in prem)
    print(f"  lag-1 serial corr {num/den:.3f}")
# tail analysis: cumulative premium, worst/best 5, exclude top-N, tail consumption
srt=sorted(incl,key=lambda r:r['iv_var']-r['rv'])
print("\n  WORST 5:", [f"{r['od']} {r['iv_var']-r['rv']:+.4f}(IV {r['iv']:.2f}/RV {r['rv_vol']:.2f})" for r in srt[:5]])
print("  BEST 5:", [f"{r['od']} {r['iv_var']-r['rv']:+.4f}" for r in srt[-5:]])
cum=sum(prem)
print(f"\n  cumulative variance-premium (sum) {cum:+.4f} | positive over full sample: {cum>0}")
for k in [1,2,3,5]:
    exP=sorted(prem)[:len(prem)-k]; exN=sorted(prem)[k:]
    print(f"  excl {k} best: mean {sum(exP)/len(exP):+.5f} | excl {k} worst: mean {sum(exN)/len(exN):+.5f}")
worst=srt[0]; ord_pos=[p for p in prem if 0<p];
if ord_pos: print(f"  tail consumption: worst obs {worst['od']} ({worst['iv_var']-worst['rv']:+.4f}) = {abs(worst['iv_var']-worst['rv'])/ (sum(ord_pos)/len(ord_pos)):.0f} average positive months")
# by era
for e0,e1,nm in [(2020,2021,'2020-21'),(2022,2023,'2022-23'),(2024,2026,'2024-26')]:
    sub=[r['iv_var']-r['rv'] for r in incl if e0<=int(r['od'][:4])<=e1]
    if sub: print(f"  era {nm}: mean {sum(sub)/len(sub):+.5f} n{len(sub)}")
print("\nDeferred (per protocol, not begun): constant-30d interpolation, full-monthly overlap-aware, SPX-AM & SPY replications, Phase 1B surface.")
