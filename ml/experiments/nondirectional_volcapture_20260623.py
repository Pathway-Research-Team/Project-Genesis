# [options-economist 2026-06-23] Re-test the KILLED contraction-straddle (and its short-vol inverse) on REAL cached SPY 0DTE pricing.
# Reason: the 6/17 contraction-straddle KILL used a Black-Scholes PROXY (unsourced IV .13/.18/.22, flat 6% spread).
#         We now have 1032 cached true 09:45 0DTE call+put bid/ask snapshots for SPY. Price the exact mechanism for real.
# Revisit: stable one-shot; re-run if QQQ/IWM 09:45 snapshots reach SPY's coverage (QQQ has 1032, IWM 740).
#
# PRE-REGISTERED GATE (declared before reading results, mirrors premium_sell_0dte / event_volcrush gates):
#   A cell is a LEAD only if: mean net $/sh > 0 AND day-block 95% CI lower bound > 0
#   AND it beats the random-day null (p < 0.05, same-count random 0DTE days, same structure)
#   AND the sign holds in >= 3 of 4 calendar years (no single-year artifact).
#   Long-straddle WIN target (the user's 75-85%) is secondary; dollars + CI are the judge.
#
# STRUCTURES (all entered 09:45, settled at 16:00 intrinsic, CORRECT payoff — NO per-leg clip):
#   LONG straddle  : buy ATM call+put @ ASK; net = |eod-K| - (cAsk+pAsk) - 2*FEE   (the KILLED 6/17 play, real px)
#   SHORT straddle : sell ATM call+put @ BID; net = (cBid+pBid) - |eod-K| - 2*FEE  (naked; risk undefined — sizing flag)
#   IRON CONDOR    : short ~EM OTM call+put @ BID, long $5 wings @ ASK; CORRECT condor payoff, defined risk
# DAY-TYPE buckets (the discovery question): ALL / contraction(NR7 daily) / inside-bar / calm-VIX(<15) / OPEX
import os, sys, glob
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,'.cache')
RNG=np.random.default_rng(11); FEE=0.02; W=5.0
TK='SPY'

# ---- load minute (per-year) -> RTH day frames ----
def load_min():
    fs=sorted(glob.glob(f'{C}/min_{TK}_*.parquet'))
    # use the non-overlapping per-year files (avoid the 2025-2026 combo dup)
    use=[f for f in fs if any(y in os.path.basename(f) for y in ['2020-01-01_2020','2021-01-01_2021','2022-01-01_2022','2023-01-01_2023','2024-01-01_2024','2025-01-01_2025-12','2026-01-01_2026-06-10'])]
    m=pd.concat([pd.read_parquet(f) for f in use]).sort_index()
    m=m[~m.index.duplicated(keep='first')]
    m=m[(m.index.time>=pd.Timestamp('09:30').time())&(m.index.time<=pd.Timestamp('16:00').time())]
    return m
MIN=load_min()
BYDAY={int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index()
       for k,v in MIN.groupby(pd.to_datetime(MIN.index).normalize()).__iter__()}

# ---- daily OHLC for contraction signals (from minute) ----
daily=MIN.resample('1D').agg(O=('Open','first'),H=('High','max'),L=('Low','min'),Cl=('Close','last')).dropna()
daily['rng']=daily.H-daily.L
daily['nr7']=daily.rng==daily.rng.rolling(7).min()
daily['ib']=(daily.H<daily.H.shift(1))&(daily.L>daily.L.shift(1))
daily['di']=daily.index.map(lambda d:int(pd.Timestamp(d).strftime('%Y%m%d')))
SIG={r.di:dict(nr7=bool(r.nr7),ib=bool(r.ib)) for r in daily.itertuples()}

# ---- aux: VIX (prior close) + opex ----
try:
    vix=pd.read_parquet(f'{C}/vix_termstructure.parquet').sort_index()
    vix.index=[int(pd.Timestamp(d).strftime('%Y%m%d')) for d in vix.index]
    VIX={list(vix.index)[i]:float(vix['VIX'].iloc[i-1]) for i in range(1,len(vix))}
except Exception: VIX={}
try:
    OPEX=set(int(x) for x in pd.read_parquet(f'{C}/opex_dates.parquet')['date'].dt.strftime('%Y%m%d'))
except Exception: OPEX=set()

def spot_at(d,hhmm='09:45'):
    t=pd.Timestamp(hhmm).time(); sub=d[d.index.time<=t]
    return float(sub['Close'].iloc[-1]) if len(sub) else np.nan
def chain(day,right):  # right 'P'->opt0dte, 'C'->opt0dteC
    f=f'{C}/{"opt0dteC" if right=="C" else "opt0dte"}_{TK}_{day}.parquet'
    return pd.read_parquet(f) if os.path.exists(f) else pd.DataFrame()
def atm(ch,spot):
    k=ch['strike'].values; K=k[np.argmin(np.abs(k-spot))]
    r=ch.loc[ch['strike']==K]
    return K,float(r['bid'].iloc[0]),float(r['ask'].iloc[0])

days=sorted(d for d in SIG if d in BYDAY and os.path.exists(f'{C}/opt0dte_{TK}_{d}.parquet'))
rows=[]
for day in days:
    d=BYDAY[day]; spot=spot_at(d); eod=float(d['Close'].iloc[-1])
    if not(spot>0 and eod>0): continue
    pch=chain(day,'P'); cch=chain(day,'C')
    if pch.empty or cch.empty: continue
    Kp,pb,pa=atm(pch,spot); Kc,cb,ca=atm(cch,spot)
    if Kp!=Kc: 
        # align to common strike nearest spot present in both
        common=sorted(set(pch.strike)&set(cch.strike))
        if not common: continue
        K=min(common,key=lambda k:abs(k-spot))
        pb=float(pch.loc[pch.strike==K,'bid'].iloc[0]); pa=float(pch.loc[pch.strike==K,'ask'].iloc[0])
        cb=float(cch.loc[cch.strike==K,'bid'].iloc[0]); ca=float(cch.loc[cch.strike==K,'ask'].iloc[0])
    else: K=Kp
    if min(ca,pa)<=0 or min(cb,pb)<0: continue
    intr=abs(eod-K)
    long_net = intr-(ca+pa)-2*FEE
    short_net= (cb+pb)-intr-2*FEE
    straddle_mid=(cb+ca)/2+(pb+pa)/2
    # condor: shorts ~ straddle-mid (1x EM) OTM, $5 wings
    em=straddle_mid
    csk=sorted(k for k in cch.strike if k>=K+em); psk=sorted((k for k in pch.strike if k<=K-em),reverse=True)
    c_net=np.nan; breach=np.nan
    if csk and psk:
        sC=csk[0]; sP=psk[0]
        lc=[k for k in cch.strike if k>=sC+W]; lp=[k for k in pch.strike if k<=sP-W]
        if lc and lp:
            lC=lc[0]; lP=max(lp)
            sCb=float(cch.loc[cch.strike==sC,'bid'].iloc[0]); lCa=float(cch.loc[cch.strike==lC,'ask'].iloc[0])
            sPb=float(pch.loc[pch.strike==sP,'bid'].iloc[0]); lPa=float(pch.loc[pch.strike==lP,'ask'].iloc[0])
            cred=(sCb-lCa)+(sPb-lPa)
            if cred>0:
                owed=min(max(0,eod-sC)-max(0,eod-lC),lC-sC)+min(max(0,sP-eod)-max(0,lP-eod),sP-lP)
                c_net=cred-owed-4*FEE
                breach=1 if (eod>sC or eod<sP) else 0
    s=SIG[day]
    rows.append(dict(day=day,yr=int(str(day)[:4]),K=K,spot=spot,eod=eod,move_pct=100*intr/spot,
                     straddle=straddle_mid,straddle_pct=100*straddle_mid/spot,
                     long_net=long_net,short_net=short_net,condor_net=c_net,breach=breach,
                     nr7=s['nr7'],ib=s['ib'],vix=VIX.get(day,np.nan),opex=day in OPEX))
df=pd.DataFrame(rows)
print(f"priced {len(df)} SPY 0DTE days {df.day.min()}..{df.day.max()}  (real 09:45 call+put bid/ask, 16:00 settle)")
print(f"mean implied move (ATM straddle) {df.straddle_pct.mean():.2f}% of spot | mean realized |move| {df.move_pct.mean():.2f}%")
print(f"  straddle over-pricing (impl-real) {df.straddle_pct.mean()-df.move_pct.mean():+.2f}% (positive => seller edge before cost)\n")

def bci(x,key,n=4000):
    x=np.asarray(x,float); key=np.asarray(key); m=np.isfinite(x); x=x[m]; key=key[m]
    if len(x)<10: return (np.nan,np.nan)
    u=np.unique(key); by={k:x[key==k] for k in u}
    bs=[np.concatenate([by[k] for k in RNG.choice(u,len(u))]).mean() for _ in range(n)]
    return np.percentile(bs,2.5),np.percentile(bs,97.5)

def null_p(sub_net, all_net, n=2000):
    """random same-count 0DTE days from the full population; p = share of random means >= observed (long) or <= (varies)."""
    sub_net=np.asarray(sub_net,float); sub_net=sub_net[np.isfinite(sub_net)]
    all_net=np.asarray(all_net,float); all_net=all_net[np.isfinite(all_net)]
    k=len(sub_net); obs=sub_net.mean()
    draws=np.array([all_net[RNG.choice(len(all_net),k,replace=False)].mean() for _ in range(n)])
    # two-sided-ish: how often random is at least as extreme in the favorable direction
    return float((draws>=obs).mean()) if obs>0 else float((draws<=obs).mean())

def report(name, sub, col):
    net=sub[col].values; net=net[np.isfinite(net)]
    if len(net)<25: print(f"  {name:<22} n={len(net):>4} (thin)"); return
    win=np.mean(net>0); lo,hi=bci(net,sub['yr'].values[np.isfinite(sub[col].values)])
    yrs={y:np.mean(g[col].dropna()>0)*0+g[col].dropna().mean() for y,g in sub.groupby('yr')}
    ysign=sum(1 for y,v in yrs.items() if np.isfinite(v) and v>0)
    flag=' <==POS-CI' if (np.isfinite(lo) and lo>0) else ''
    print(f"  {name:<22} n={len(net):>4} win={win:>4.0%} exp={net.mean():>+6.3f} CI[{lo:>+6.3f},{hi:>+6.3f}] med={np.median(net):>+6.3f} yrs+={ysign}/{len(yrs)}{flag}")

for col,label in [('long_net','LONG straddle (buy vol @ ask)  — the 6/17 KILLED play, REAL px'),
                  ('short_net','SHORT straddle (sell vol @ bid) — naked, risk-undefined'),
                  ('condor_net','IRON CONDOR (~1x EM shorts, $5 wings) — defined risk, CORRECT payoff')]:
    print(f"\n=== {label} ===")
    report('ALL days',df,col)
    report('NR7 contraction',df[df.nr7],col)
    report('inside-bar',df[df.ib],col)
    report('calm prior VIX<15',df[df.vix<15],col)
    report('high prior VIX>20',df[df.vix>20],col)
    report('OPEX',df[df.opex],col)
    # null for the headline contraction bucket
    sub=df[df.nr7]
    if sub[col].notna().sum()>=25:
        p=null_p(sub[col],df[col]); print(f"     NR7 random-day null p={p:.3f} (contraction vs random same-count)")
print(f"\n  condor breach rate ALL {df.breach.mean():.0%}  | NR7 {df[df.nr7].breach.mean():.0%}")
df.to_parquet(f'{C}/nondirectional_volcapture_SPY.parquet')
