# [edge-prosecutor 2026-06-23] Cross-ticker prosecution of the NR7-gated 0DTE short-vol iron condor (SPY survivor -> QQQ/IWM replication + path/assignment audit).
# Reason: SPY NR7 condor +0.499/sh CI[+0.409,+0.619] 5/5yr is the lab's strongest LEAD; SURVIVOR requires it REPLICATE on QQQ & IWM
#         under the same gate AND survive hostile fills per-ticker AND survive a path-honest / assignment-honest accounting
#         (the realism gap the cash-settled XSP avoided; SPY/QQQ/IWM are American/physically-settled).
# Revisit: stable one-shot. Pre-registered gate declared in-code below; mirrors nondirectional_volcapture_20260623.py / promote gate logic.
# Trains/promotes/imports NOTHING into serving. CACHED minute parquet + CACHED 09:45 0DTE bid/ask snapshots only (IWM calls pulled once via _pull_iwm_calls).
#
# PRE-REGISTERED GATE (declared before reading QQQ/IWM/path results):
#   LEAD-confirms-on-a-ticker iff: mean net $/sh > 0 AND day-block 95% CI-low > 0 AND beats random-day null (p<0.05) AND sign holds >=3/4 calendar yrs.
#   SURVIVOR (greenlight) iff ALL of: (1) NR7 edge REPLICATES on QQQ AND IWM under that gate, (2) survives hostile-fill stress per ticker,
#                                     (3) survives path-honest / assignment-honest accounting. Any one fails -> LEAD->KILL or SPY-ONLY-ARTIFACT.
import os, sys, glob
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,'.cache')
RNG=np.random.default_rng(11); W=5.0

def load_min(tk):
    # prefer the single combined file (QQQ/IWM); else per-year non-overlapping files (SPY) — same set the original SPY script used.
    comb=f'{C}/min_{tk}_2019-06-01_2026-06-10.parquet'
    if os.path.exists(comb):
        use=[comb]
    else:
        fs=sorted(glob.glob(f'{C}/min_{tk}_*.parquet'))
        yrs=['2019-06-01_2019','2020-01-01_2020','2021-01-01_2021','2022-01-01_2022','2023-01-01_2023','2024-01-01_2024','2025-01-01_2025-12','2026-01-01_2026-06-10']
        use=[f for f in fs if any(y in os.path.basename(f) for y in yrs)]
    m=pd.concat([pd.read_parquet(f) for f in use]).sort_index()
    m=m[~m.index.duplicated(keep='first')]
    m=m[(m.index.time>=pd.Timestamp('09:30').time())&(m.index.time<=pd.Timestamp('16:00').time())]
    return m

def daily_signals(MIN):
    daily=MIN.resample('1D').agg(O=('Open','first'),H=('High','max'),L=('Low','min'),Cl=('Close','last')).dropna()
    daily['rng']=daily.H-daily.L
    daily['nr7']=daily.rng==daily.rng.rolling(7).min()
    daily['ib']=(daily.H<daily.H.shift(1))&(daily.L>daily.L.shift(1))
    daily['di']=daily.index.map(lambda d:int(pd.Timestamp(d).strftime('%Y%m%d')))
    return {r.di:dict(nr7=bool(r.nr7),ib=bool(r.ib)) for r in daily.itertuples()}

def spot_at(d,hhmm='09:45'):
    t=pd.Timestamp(hhmm).time(); sub=d[d.index.time<=t]
    return float(sub['Close'].iloc[-1]) if len(sub) else np.nan
def chain(tk,day,right):
    f=f'{C}/{"opt0dteC" if right=="C" else "opt0dte"}_{tk}_{day}.parquet'
    return pd.read_parquet(f) if os.path.exists(f) else pd.DataFrame()
def atm(ch,spot):
    k=ch['strike'].values; K=k[np.argmin(np.abs(k-spot))]
    r=ch.loc[ch['strike']==K]; return K,float(r['bid'].iloc[0]),float(r['ask'].iloc[0])

def price_ticker(tk, FEE=0.02, SLIP=0.0):
    """SLIP = $/leg credit haircut (shorts filled SLIP worse on bid, longs SLIP worse on ask). FEE = $/sh on 4 legs."""
    MIN=load_min(tk); SIG=daily_signals(MIN)
    BYDAY={int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index()
           for k,v in MIN.groupby(pd.to_datetime(MIN.index).normalize()).__iter__()}
    days=sorted(d for d in SIG if d in BYDAY and os.path.exists(f'{C}/opt0dte_{tk}_{d}.parquet')
                and os.path.exists(f'{C}/opt0dteC_{tk}_{d}.parquet'))
    rows=[]
    for day in days:
        d=BYDAY[day]; spot=spot_at(d); eod=float(d['Close'].iloc[-1])
        if not(spot>0 and eod>0): continue
        pch=chain(tk,day,'P'); cch=chain(tk,day,'C')
        if pch.empty or cch.empty: continue
        Kp,pb,pa=atm(pch,spot); Kc,cb,ca=atm(cch,spot)
        if Kp!=Kc:
            common=sorted(set(pch.strike)&set(cch.strike))
            if not common: continue
            K=min(common,key=lambda k:abs(k-spot))
            pb=float(pch.loc[pch.strike==K,'bid'].iloc[0]); pa=float(pch.loc[pch.strike==K,'ask'].iloc[0])
            cb=float(cch.loc[cch.strike==K,'bid'].iloc[0]); ca=float(cch.loc[cch.strike==K,'ask'].iloc[0])
        else: K=Kp
        if min(ca,pa)<=0 or min(cb,pb)<0: continue
        straddle_mid=(cb+ca)/2+(pb+pa)/2
        em=straddle_mid
        csk=sorted(k for k in cch.strike if k>=K+em); psk=sorted((k for k in pch.strike if k<=K-em),reverse=True)
        c_net=np.nan; breach=np.nan; sC=sP=lC=lP=np.nan; cred=np.nan
        # full condor (both sides)
        if csk and psk:
            sC=csk[0]; sP=psk[0]
            lc=[k for k in cch.strike if k>=sC+W]; lp=[k for k in pch.strike if k<=sP-W]
            if lc and lp:
                lC=lc[0]; lP=max(lp)
                sCb=float(cch.loc[cch.strike==sC,'bid'].iloc[0]); lCa=float(cch.loc[cch.strike==lC,'ask'].iloc[0])
                sPb=float(pch.loc[pch.strike==sP,'bid'].iloc[0]); lPa=float(pch.loc[pch.strike==lP,'ask'].iloc[0])
                # hostile fill: short fills SLIP lower, long fills SLIP higher
                cred=((sCb-SLIP)-(lCa+SLIP))+((sPb-SLIP)-(lPa+SLIP))
                if cred>0:
                    owed=min(max(0,eod-sC)-max(0,eod-lC),lC-sC)+min(max(0,sP-eod)-max(0,lP-eod),sP-lP)
                    c_net=cred-owed-4*FEE
                    breach=1 if (eod>sC or eod<sP) else 0
        # put-credit-spread-only (IWM fallback parity / general cross-check)
        pcs_net=np.nan; pcs_breach=np.nan
        if psk:
            sP2=psk[0]; lp=[k for k in pch.strike if k<=sP2-W]
            if lp:
                lP2=max(lp)
                sPb=float(pch.loc[pch.strike==sP2,'bid'].iloc[0]); lPa=float(pch.loc[pch.strike==lP2,'ask'].iloc[0])
                cred2=(sPb-SLIP)-(lPa+SLIP)
                if cred2>0:
                    owed2=min(max(0,sP2-eod)-max(0,lP2-eod),sP2-lP2)
                    pcs_net=cred2-owed2-2*FEE
                    pcs_breach=1 if eod<sP2 else 0
        s=SIG[day]
        rows.append(dict(day=day,yr=int(str(day)[:4]),K=K,spot=spot,eod=eod,
                         sC=sC,sP=sP,lC=lC,lP=lP,cred=cred,straddle=straddle_mid,
                         condor_net=c_net,breach=breach,pcs_net=pcs_net,pcs_breach=pcs_breach,
                         nr7=s['nr7'],ib=s['ib']))
    return pd.DataFrame(rows)

def bci(x,key,n=4000):
    x=np.asarray(x,float); key=np.asarray(key); m=np.isfinite(x); x=x[m]; key=key[m]
    if len(x)<10: return (np.nan,np.nan)
    u=np.unique(key); by={k:x[key==k] for k in u}
    bs=[np.concatenate([by[k] for k in RNG.choice(u,len(u))]).mean() for _ in range(n)]
    return np.percentile(bs,2.5),np.percentile(bs,97.5)

def null_p(sub_net, all_net, n=2000):
    sub_net=np.asarray(sub_net,float); sub_net=sub_net[np.isfinite(sub_net)]
    all_net=np.asarray(all_net,float); all_net=all_net[np.isfinite(all_net)]
    k=len(sub_net); obs=sub_net.mean()
    draws=np.array([all_net[RNG.choice(len(all_net),k,replace=False)].mean() for _ in range(n)])
    return float((draws>=obs).mean()) if obs>0 else float((draws<=obs).mean())

def report(tag,sub,col,allcol_df=None):
    net=sub[col].values; net=net[np.isfinite(net)]
    if len(net)<25:
        print(f"  {tag:<34} n={len(net):>4} (thin)"); return dict(n=len(net))
    win=np.mean(net>0); lo,hi=bci(net,sub['yr'].values[np.isfinite(sub[col].values)])
    yrs={y:g[col].dropna().mean() for y,g in sub.groupby('yr')}
    ysign=sum(1 for y,v in yrs.items() if np.isfinite(v) and v>0)
    p=np.nan
    if allcol_df is not None:
        p=null_p(sub[col],allcol_df[col])
    flag=' <==POS-CI' if (np.isfinite(lo) and lo>0) else ''
    print(f"  {tag:<34} n={len(net):>4} win={win:>4.0%} exp={net.mean():>+6.3f} CI[{lo:>+6.3f},{hi:>+6.3f}] yrs+={ysign}/{len(yrs)} null_p={p:.3f}{flag}")
    return dict(n=len(net),win=win,exp=net.mean(),lo=lo,hi=hi,ysign=ysign,nyr=len(yrs),p=p)

if __name__=='__main__':
    tks=sys.argv[1:] or ['SPY','QQQ','IWM']
    for tk in tks:
        print(f"\n{'='*78}\n{tk}  (real 09:45 call+put bid/ask, 16:00 intrinsic settle, correct condor payoff)\n{'='*78}")
        base=price_ticker(tk,FEE=0.02,SLIP=0.0)
        if len(base)==0: print("  NO DATA"); continue
        base.to_parquet(f'{C}/nr7_xticker_{tk}.parquet')
        has_condor=base['condor_net'].notna().sum()
        print(f"priced {len(base)} {tk} 0DTE days {base.day.min()}..{base.day.max()} | condor-priceable={has_condor} | NR7 days={base.nr7.sum()}")
        for col,lab in [('condor_net','IRON CONDOR'),('pcs_net','PUT-CREDIT-SPREAD only')]:
            if base[col].notna().sum()<25:
                print(f"\n  --- {lab}: too few priceable ({base[col].notna().sum()}) ---"); continue
            print(f"\n  --- {lab} | BASE FILLS (fee 0.02, slip 0) ---")
            report('ALL days',base,col,base)
            report('NR7 contraction',base[base.nr7],col,base)
            report('inside-bar',base[base.ib],col,base)
        # hostile fills
        host=price_ticker(tk,FEE=0.05,SLIP=0.20)
        print(f"\n  --- HOSTILE FILLS (fee 0.05, +$0.20/leg credit slippage) ---")
        for col,lab in [('condor_net','IRON CONDOR'),('pcs_net','PUT-CREDIT-SPREAD only')]:
            if host[col].notna().sum()<25: continue
            report(f'{lab} ALL',host,col,host)
            report(f'{lab} NR7',host[host.nr7],col,host)
        # mid hostile (+$0.10/leg) for the condor NR7 only
        mid=price_ticker(tk,FEE=0.05,SLIP=0.10)
        if mid['condor_net'].notna().sum()>=25:
            print(f"\n  --- MID HOSTILE (fee 0.05, +$0.10/leg) condor NR7 ---")
            report('condor NR7 mid-hostile',mid[mid.nr7],'condor_net',mid)
        print(f"\n  breach rate (condor): ALL {base['breach'].mean():.1%} | NR7 {base[base.nr7]['breach'].mean():.1%}")
        print(f"  breach rate (PCS):    ALL {base['pcs_breach'].mean():.1%} | NR7 {base[base.nr7]['pcs_breach'].mean():.1%}")
