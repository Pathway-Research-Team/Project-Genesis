# NSE-0008 Phase 1A.6 — COSTED downside-corridor variance gate. SPXW strips 2020-2026 only.
# Corridor implied variance = truncated CBOE strip (strikes >= boundary B). Corridor realized =
# squared SPX log-returns counted only while prior close >= B. Premium = corridor_IV - corridor_RV.
import os, sys, math, json, urllib.request, statistics
from datetime import datetime, timedelta, date
sys.path.insert(0, os.path.join('ml','experiments','confluence'))
import theta_client as TC
T_DIR="C:/Users/thoma/AppData/Local/Temp"; RATE=0.045
def load_csv(fp):
    d={}
    for i,l in enumerate(open(fp)):
        if i==0: continue
        p=l.strip().split(',')
        if len(p)<2 or p[1] in('','.'): continue
        try: d[p[0]]=float(p[1])
        except: pass
    return d
SPX=load_csv(f"{T_DIR}/spx_gspc.csv"); spxd=sorted(SPX)

# ---- Black-Scholes for validation ----
def ncdf(x): return 0.5*(1+math.erf(x/math.sqrt(2)))
def bs(S,K,T,r,sig,cp):
    d1=(math.log(S/K)+(r+0.5*sig*sig)*T)/(sig*math.sqrt(T)); d2=d1-sig*math.sqrt(T)
    return S*ncdf(d1)-K*math.exp(-r*T)*ncdf(d2) if cp=='C' else K*math.exp(-r*T)*ncdf(-d2)-S*ncdf(-d1)

# ---- corridor model-free variance (Blo=0 -> ordinary) ----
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
def mf_corr(Cmid,Pmid,T,r,Blo=0.0):
    both=sorted(set(Cmid)&set(Pmid))
    if len(both)<3: return None
    st=sorted(set(Cmid)|set(Pmid)); F=forward(both,Cmid,Pmid,T,r)
    below=[k for k in st if k<F]
    if not below: return None
    K0=max(below)
    used=sorted(set(trim(sorted([k for k in st if k<=K0],reverse=True),Pmid))|set(trim(sorted([k for k in st if k>=K0]),Cmid)))
    used=[k for k in used if k>=Blo]
    if len(used)<4: return None
    ct=0.0
    for i,K in enumerate(used):
        dK=used[1]-used[0] if i==0 else used[-1]-used[-2] if i==len(used)-1 else (used[i+1]-used[i-1])/2
        Q=Pmid.get(K) if K<K0 else Cmid.get(K) if K>K0 else (Cmid.get(K,0)+Pmid.get(K,0))/2
        if Q and Q>0: ct+=(dK/(K*K))*math.exp(r*T)*Q
    return (2/T)*ct-(1/T)*((F/K0-1)**2)
def fwd_only(Cmid,Pmid,T,r):
    both=sorted(set(Cmid)&set(Pmid)); return forward(both,Cmid,Pmid,T,r) if len(both)>=3 else None

# ---- VALIDATION SUITE ----
def validate():
    S=5000.0;T=30/365;sig=0.20;r=RATE;ks=[k for k in range(2000,8001,25)]
    C={k:bs(S,k,T,r,sig,'C') for k in ks};P={k:bs(S,k,T,r,sig,'P') for k in ks}
    F=S*math.exp(r*T)
    res=[]
    ordv=mf_corr(C,P,T,r,0.0); res.append(('no-corridor==ordinary flat', abs(math.sqrt(ordv)-sig)<0.006, f"{math.sqrt(ordv):.4f}"))
    lowb=mf_corr(C,P,T,r,0.01*F); res.append(('very-low boundary ~ordinary', abs(lowb-ordv)<1e-6, f"{math.sqrt(lowb):.4f}"))
    c90=mf_corr(C,P,T,r,0.90*F); res.append(('90% corridor < ordinary (tail removed)', c90<ordv, f"corr {c90:.4f} < ord {ordv:.4f}"))
    c80=mf_corr(C,P,T,r,0.80*F); res.append(('80% corridor > 90% corridor (more retained)', c80>c90, f"{c80:.4f}>{c90:.4f}"))
    # skew: put vol higher -> tail-removal cost larger
    Cs={k:bs(S,k,T,r,0.18,'C') for k in ks};Ps={k:bs(S,k,T,r,0.26,'P') for k in ks}
    os_=mf_corr(Cs,Ps,T,r,0.0);cs=mf_corr(Cs,Ps,T,r,0.90*F); res.append(('skew: corridor removes more under put-skew', (os_-cs)>(ordv-c90), f"skewcost {os_-cs:.4f} > flatcost {ordv-c90:.4f}"))
    res.append(('deterministic', mf_corr(C,P,T,r,0.90*F)==c90, 'repeat'))
    # missing strike near boundary
    ks2=[k for k in ks if k!=round(0.9*F/25)*25]; C2={k:C[k] for k in ks2};P2={k:P[k] for k in ks2}
    res.append(('missing boundary strike handled', mf_corr(C2,P2,T,r,0.90*F) is not None, 'ok'))
    print("=== CORRIDOR ENGINE VALIDATION ===")
    ok=all(x[1] for x in res)
    for n,p,d in res: print(f"  {'PASS' if p else 'FAIL'}  {n} ({d})")
    print(f"  -> {'VALIDATED' if ok else 'FAILED-STOP'}\n"); return ok
if not validate(): sys.exit("corridor engine validation failed")

def rv_corr(px,d0,d1,B):  # realized corridor: include r_t^2 if prior close >= B
    w=[x for x in spxd if d0<=x<=d1]
    if len(w)<5: return None,0
    days=(datetime.fromisoformat(w[-1])-datetime.fromisoformat(w[0])).days
    sq=0.0;nin=0
    for i in range(1,len(w)):
        if px[w[i-1]]>=B: sq+=math.log(px[w[i]]/px[w[i-1]])**2; nin+=1
    return (365.0/days)*sq if days>0 else None, nin
def a_wed(y,m):
    d=date(y,m,1);w=[]
    while d.month==m:
        if d.weekday()==2: w.append(d.isoformat())
        d+=timedelta(days=1)
    return w[2] if len(w)>2 else None

# ---- build 2020-2026 obs with ordinary + corridors ----
obs=[a_wed(y,m) for y in range(2020,2027) for m in range(1,13) if (y,m)<=(2026,6)]
MULT={'90%':0.90,'85%':0.85,'80%':0.80}
rows=[]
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
    exp,dte=best; ed=datetime.strptime(str(exp),'%Y%m%d').date().isoformat(); sub=ch[ch['exp']==exp]
    def cl(sd):
        d={}
        for _,r in sub[sub['right']==sd].iterrows():
            b,a=float(r['bid']),float(r['ask'])
            if a<=0 or b<0 or b>a: continue
            mid=(a+b)/2
            if mid>0 and (a-b)/mid<=0.6: d[float(r['strike'])]=mid
        return d
    C,P=cl('C'),cl('P'); T=dte/365.0
    F=fwd_only(C,P,T,RATE)
    if not F: continue
    ord_iv=mf_corr(C,P,T,RATE,0.0)
    if not ord_iv or ord_iv<=0: continue
    ord_rv,_=rv_corr(SPX,od,ed,0.0)
    rec={'od':od,'exp':ed,'dte':dte,'F':F,'ord_iv':ord_iv,'ord_rv':ord_rv,'ord_p':ord_iv-ord_rv}
    for nm,mu in MULT.items():
        B=mu*F; civ=mf_corr(C,P,T,RATE,B); crv,nin=rv_corr(SPX,od,ed,B)
        rec[nm]={'B':B,'civ':civ,'crv':crv,'cp':(civ-crv) if (civ and crv is not None) else None}
    rows.append(rec)
# non-overlap
incl=[];le=None
for r in sorted(rows,key=lambda x:x['od']):
    if le is None or r['od']>le: incl.append(r); le=r['exp']

def wilson(k,n,z=1.96):
    if n==0:return 0,0
    p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z/d*math.sqrt(p*(1-p)/n+z*z/(4*n*n));return c-h,c+h
def lcg(s):
    st=[s]
    def f(): st[0]=(1103515245*st[0]+12345)&0x7fffffff;return st[0]/0x7fffffff
    return f
def bootmean(a,reps=3000,L=3,seed=42):
    rng=lcg(seed);n=len(a);o=[]
    for _ in range(reps):
        b=[]
        while len(b)<n:
            s=int(rng()*max(1,n-L));b+=a[s:s+L]
        o.append(sum(b[:n])/n)
    o.sort();return o[int(.025*reps)],o[int(.975*reps)]
def rep(prem,lbl):
    a=[x for x in prem if x is not None];n=len(a)
    if n<3: print(f"  {lbl}: n={n} insufficient");return
    pos=sum(1 for x in a if x>0);wl,wh=wilson(pos,n);lo,hi=bootmean(a,seed=abs(hash(lbl))%99999)
    print(f"  {lbl}: n={n} mean {sum(a)/n:+.5f} CI[{lo:+.5f},{hi:+.5f}]{' >0' if lo>0 else ' SPANS0'} median {statistics.median(a):+.5f} cum {sum(a):+.4f} pos {pos}/{n}({100*pos/n:.0f}%) Wilson[{wl*100:.0f},{wh*100:.0f}]")

print(f"=== PHASE 1A.6 — costed downside corridor, SPXW 2020-2026 non-overlap (n={len(incl)}) ===\n")
print("ORDINARY (full-strip) premium:")
rep([r['ord_p'] for r in incl],'ordinary')
print("\nCOSTED CORRIDOR premium (corridor_IV - corridor_RV) — body premium AFTER paying market to drop the downside tail:")
for nm in ['90%','85%','80%']:
    rep([r[nm]['cp'] for r in incl if r[nm]['cp'] is not None], f'corridor {nm}F (primary=90%)')

# tail-removal cost decomposition (means)
print("\nTAIL-REMOVAL COST DECOMPOSITION (means over non-overlap sample):")
for nm in ['90%','85%','80%']:
    ii=[r for r in incl if r[nm]['civ'] is not None and r[nm]['crv'] is not None]
    dIV=sum(r['ord_iv']-r[nm]['civ'] for r in ii)/len(ii); dRV=sum(r['ord_rv']-r[nm]['crv'] for r in ii)/len(ii)
    print(f"  {nm}F: mean implied tail-cost removed {dIV:+.5f} | mean realized tail removed {dRV:+.5f} | net change to premium {dRV-dIV:+.5f} (realized removed - implied forfeited)")

# February 2020 reconciliation
feb=[r for r in incl if r['od'].startswith('2020-02')]
if feb:
    r=feb[0];print(f"\nFEB-2020 {r['od']}->{r['exp']} F={r['F']:.0f}")
    print(f"  ordinary: IV {r['ord_iv']:.4f} RV {r['ord_rv']:.4f} prem {r['ord_p']:+.4f}")
    for nm in ['90%','85%','80%']:
        c=r[nm];print(f"  corridor {nm}F (B={c['B']:.0f}): corrIV {c['civ']:.4f} corrRV {c['crv']:.4f} corrPrem {c['cp']:+.4f}")
    # independent realized-corridor recompute for 90%
    B=r['90%']['B'];w=[x for x in spxd if r['od']<=x<=r['exp']]
    inc=[i for i in range(1,len(w)) if SPX[w[i-1]]>=B]
    print(f"  indep 90% realized: {len(inc)}/{len(w)-1} days above B; SPX {SPX[w[0]]:.0f}->{SPX[w[-1]]:.0f}, boundary {B:.0f}")

# worst 5 for primary corridor
p90=[(r['od'],r['90%']['cp']) for r in incl if r['90%']['cp'] is not None]
p90s=sorted(p90,key=lambda x:x[1])
print(f"\n  90% corridor WORST5: {[f'{d} {v:+.4f}' for d,v in p90s[:5]]}")
print(f"  90% corridor BEST5:  {[f'{d} {v:+.4f}' for d,v in p90s[-5:]]}")
# excl feb2020 for 90%
noc=[v for d,v in p90 if not d.startswith('2020-02')]
print(f"  90% corridor excl Feb-2020: mean {sum(noc)/len(noc):+.5f} n{len(noc)}")
# 2020-2026 only (already is); modern-era note
print("\nNOTE: corridor variance != put-spread P&L; establishes no terminal option P&L, wing cost, margin, or capital survival. Methodology: truncated-CBOE-strip corridor (K>=B), daily prior-close boundary indicator for realized.")
