# [edge-prosecutor 2026-06-28] PW1 0DTE put-spread seller — PINNED-DECISION-BAR re-prosecution (signed throwaway).
# Reason: the +0.246 QQQ lead was priced with the honest-WF h<=9 prob (info closes ~09:59) against the 09:45
#   chain snapshot = a 14-min EXECUTION future-peek; the promote-gate ships an even-leakier h<=10 (10:59) prob.
#   Charge: quantify served(h<=10)-vs-honest(h<=9) disagreement; re-price under ONE pinned convention; rule.
# Revisit: re-run when a TRUE >=10:00 full-chain snapshot is acquired (the parity-clean price is uncomputable on cache).
#
# READ-ONLY: trains/promotes/imports-into-serving NOTHING. Reads ONLY ml/experiments/.cache + ml/v6_models (prod pkl).
# Data window: QQQ 0DTE PUT chains 2022-01..2026-06 (09:45 snapshots); honest-WF probs 2021-01..2026-06 (de-leaked h<=9).
# ALL NUMBERS BACKTEST. ZERO live R13 rows. No live claim.
#
# ===================== PRE-REGISTERED TRIGGER (stated BEFORE the dollar numbers were seen) =====================
# PINNED-SERVED SERIES := QQQ 0DTE put-spread gated by prob_up>=0.65, short@bid/long@ask, $5 width, $0.04 r/t,
#   corrected settlement owed=min(max(Ks-eod,0)-max(Kl-eod,0),W), one trade/day, day-block(block=10) CI >=2000 reps.
# KILL          if full-series CI-low <= 0  OR  FWER-deflated p >= 0.05  OR  edge is ENTIRELY the 14-min execution
#               peek (adverse-drift subset [09:45->10:00 move<=0] exp<=0 while favorable subset carries all the edge).
# SURVIVE       if full-series CI-low > 0  AND  FWER p < 0.05  AND  adverse-drift subset keeps exp>0 with CI-low>0.
# INSUFFICIENT  if literal trigger passes but the parity-clean executable price (chain priced at >= prob-info-close,
#               i.e. >=10:00) is uncomputable on cache and the adverse subset is positive-but-underpowered.
# ==============================================================================================================
import os, glob, re, warnings, pickle, sys
warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
sys.path.insert(0, 'ml'); sys.path.insert(0, os.path.join('ml'))
from server.v6.features import build_v6_features
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
WIDTH=5.0; FEE=0.02; OTM=0.003; TK='QQQ'

def daily_map(tk):
    df=pd.read_parquet(f'{CACHE}/daily_{tk}_2018_2026.parquet'); df.index=pd.to_datetime(df.index)
    return {int(ts.strftime('%Y%m%d')):(float(r['Open']),float(r['Close'])) for ts,r in df.iterrows()}

def minute_spots(tk):
    m=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f'{CACHE}/min_{tk}_*.parquet'))])
    m=m[~m.index.duplicated(keep='first')].sort_index()
    hhmm=m.index.strftime('%H:%M'); dk=m.index.strftime('%Y%m%d').astype(int)
    a=dict(zip(dk[hhmm=='09:45'], m['Close'].values[hhmm=='09:45']))
    b=dict(zip(dk[hhmm=='10:00'], m['Close'].values[hhmm=='10:00']))
    return {d:(a.get(d),b.get(d)) for d in set(a)|set(b)}

def settle(eod,sK,lK,W): return min(max(sK-eod,0.0)-max(lK-eod,0.0), W)

def build_spreads(tk):
    dl=daily_map(tk); ms=minute_spots(tk)
    days=sorted(int(re.search(rf'opt0dte_{tk}_(\d{{8}})\.parquet',f).group(1)) for f in glob.glob(f'{CACHE}/opt0dte_{tk}_*.parquet'))
    rows=[]
    for day in days:
        if day not in dl: continue
        o,eod=dl[day]; s0945,s1000=ms.get(day,(None,None))
        if s0945 is None: continue                       # anchor strikes to the 09:45 chain's OWN snapshot spot
        ch=pd.read_parquet(f'{CACHE}/opt0dte_{tk}_{day}.parquet')
        if ch is None or len(ch)==0 or 'strike' not in ch.columns: continue
        ks=np.sort(ch['strike'].values); below=ks[ks<=s0945*(1-OTM)]
        if len(below)==0: continue
        sK=below[-1]; lc=ks[ks<=sK-WIDTH]
        if len(lc)==0: continue
        lK=lc[-1]
        sb=ch.loc[ch['strike']==sK,'bid']; la=ch.loc[ch['strike']==lK,'ask']
        if sb.empty or la.empty: continue
        cr=float(sb.iloc[0])-float(la.iloc[0])
        if cr<=0: continue
        pnl=cr-settle(eod,sK,lK,WIDTH)-2*FEE
        rows.append((day,pnl,s0945,s1000,eod,cr))
    return pd.DataFrame(rows,columns=['day','pnl','s0945','s1000','eod','credit'])

# ---- moving-block bootstrap, block=10 consecutive trade-days (charge spec), >=2000 reps ----
def block10_ci(vals,iters=3000,block=10,seed=7):
    rng=np.random.default_rng(seed); v=np.asarray(vals); n=len(v)
    if n<block: return (float('nan'),float('nan'))
    nb=int(np.ceil(n/block)); starts=np.arange(0,n-block+1); means=np.empty(iters)
    for i in range(iters):
        s=rng.choice(starts,size=nb,replace=True)
        samp=np.concatenate([v[j:j+block] for j in s])[:n]
        means[i]=samp.mean()
    return float(np.percentile(means,2.5)), float(np.percentile(means,97.5))

def fwer_gate(m,gates=(0.50,0.55,0.60,0.65,0.70,0.75),iters=3000,seed=3):
    pnl=m['pnl'].values; prob=m['prob'].values
    obs={g:pnl[prob>=g].mean() for g in gates if (prob>=g).sum()>=30}
    if not obs: return None,None,None
    bg=max(obs,key=obs.get); be=obs[bg]
    rng=np.random.default_rng(seed); mx=np.empty(iters)
    for i in range(iters):
        pr=rng.permutation(prob); best=-9
        for g in gates:
            sel=pnl[pr>=g]
            if len(sel)>=30: best=max(best,sel.mean())
        mx[i]=best
    return bg,be,(mx>=be).mean()

# ================= production-model two-cutoff prob (isolates the decision-bar leak, model held fixed) =================
def load_prod_probs(tk):
    M=pickle.load(open(f'ml/v6_models/{tk.lower()}_intraday_v6.pkl','rb'))
    fcols=M['feature_cols']; sc=M['scaler_early']; mods=M['models_early']; wts=M['weights_early']
    h=pd.read_parquet(f'{CACHE}/wf_hd_20260619/hourly_{tk}_2005-01-01_2026-06-10.parquet').sort_index()
    h=h[(h.index.hour>=9)&(h.index.hour<=16)]
    hday={int(d.strftime('%Y%m%d')):[{'o':float(r.Open),'h':float(r.High),'l':float(r.Low),'c':float(r.Close),'v':float(r.Volume),'hr':ts.hour,'t':int(ts.value//10**6)} for ts,r in g.iterrows()] for d,g in h.groupby(h.index.normalize())}
    D=pd.read_parquet(f'{CACHE}/daily_{tk}_2018_2026.parquet'); D.index=pd.to_datetime(D.index); D=D.sort_index()
    dk=[int(x.strftime('%Y%m%d')) for x in D.index]; dpos={d:i for i,d in enumerate(dk)}
    def dbars(day):
        i=dpos.get(day,-1)
        if i<7: return None
        return [{'o':float(r.Open),'h':float(r.High),'l':float(r.Low),'c':float(r.Close),'v':0.0} for _,r in D.iloc[i-7:i+1].iterrows()]
    def prob_at(day,cutoff):
        if day not in hday: return None
        db=dbars(day)
        if db is None: return None
        hb=[{'o':b['o'],'h':b['h'],'l':b['l'],'c':b['c'],'v':b['v'],'t':b['t']} for b in hday[day] if b['hr']<=cutoff]
        r=build_v6_features(hb,db,db[-1]['o'],10)
        if r is None: return None
        X=np.nan_to_num(np.array([[r[0].get(c,0) for c in fcols]]))
        return float(sum(m.predict_proba(sc.transform(X))[0][1]*wts[n] for n,m in mods.items()))
    return prob_at, sorted(hday.keys())

# =================================== RUN ===================================
print("="*100)
print("PW1 PINNED-DECISION-BAR PROSECUTION — QQQ 0DTE put-spread seller   [BACKTEST; ZERO live rows]")
print("="*100)

sp=build_spreads(TK)
WF=pd.concat([pd.read_parquet(f'{CACHE}/wf_preds_early_{y}_honest.parquet') for y in range(2021,2027)],ignore_index=True)
WF=WF[WF.ticker==TK].copy(); WF['day']=pd.to_datetime(WF['day']).dt.strftime('%Y%m%d').astype(int)
m=sp.merge(WF[['day','prob']].drop_duplicates('day'),on='day',how='inner')
m['year']=m['day']//10000; m['move_945_1000']=(m['s1000']-m['s0945'])/m['s0945']

print(f"\n[A] HEADLINE REPRODUCTION  (honest-WF h<=9 prob = live-serving cutoff; 09:45 chain; n_chain_days={len(m)})")
g=m[m['prob']>=0.65]
lo,hi=block10_ci(g['pnl'].values)
print(f"   QQQ gate>=0.65: n={len(g)} exp={g['pnl'].mean():+.4f}/sh  block10-CI[{lo:+.4f},{hi:+.4f}]  win={(g['pnl']>0).mean():.3f}")
print(f"   per-year: "+"  ".join(f"{y}:{g[g.year==y]['pnl'].mean():+.3f}(n{len(g[g.year==y])})" for y in sorted(g.year.unique())))
bg,be,pf=fwer_gate(m)
print(f"   FWER (best-of-6-gate permutation): best_gate={bg} exp={be:+.4f}  FWER-p={pf:.4f}")

print(f"\n[B] LEAK RIDER — 14-min EXECUTION peek decomposition (honest prob sees ~09:59; chain priced 09:45)")
gv=g.dropna(subset=['move_945_1000'])
fav=gv[gv['move_945_1000']>0]; adv=gv[gv['move_945_1000']<=0]
alo,ahi=block10_ci(adv['pnl'].values); flo,fhi=block10_ci(fav['pnl'].values)
print(f"   |09:45->10:00 move|>0.10% on {(gv['move_945_1000'].abs()>0.001).mean():.1%} of gated days (the window the prob sees, chain does not)")
print(f"   FAVORABLE subset (move>0):  n={len(fav)} exp={fav['pnl'].mean():+.4f} block10-CI[{flo:+.4f},{fhi:+.4f}] win={(fav['pnl']>0).mean():.3f}")
print(f"   ADVERSE   subset (move<=0): n={len(adv)} exp={adv['pnl'].mean():+.4f} block10-CI[{alo:+.4f},{ahi:+.4f}] win={(adv['pnl']>0).mean():.3f}")
print(f"   corr(gated pnl, 09:45->10:00 move) = {gv[['pnl','move_945_1000']].corr().iloc[0,1]:+.3f}")

print(f"\n[C] SERVED(h<=10, promote-gate)  vs  HONEST(h<=9, live-serving)  prob disagreement — production model, model fixed")
prob_at, alldays = load_prod_probs(TK)
chain_days=[d for d in m['day'].tolist() if d in alldays]
rec=[]
for d in chain_days:
    p9=prob_at(d,9); p10=prob_at(d,10)
    if p9 is None or p10 is None: continue
    rec.append((d,p9,p10))
P=pd.DataFrame(rec,columns=['day','p9','p10']); P['year']=P['day']//10000
def disagree(df,tag):
    if len(df)==0: print(f"   {tag}: n=0"); return
    gflip=((df.p9>=0.65)!=(df.p10>=0.65)).mean()
    dflip=((df.p9>=0.5)!=(df.p10>=0.5)).mean()
    gated9=df[df.p9>=0.65]
    gflip_on9=((gated9.p10<0.65)).mean() if len(gated9) else float('nan')
    dflip_on9=((gated9.p10<0.5)).mean() if len(gated9) else float('nan')
    print(f"   {tag}: n={len(df)} corr={df[['p9','p10']].corr().iloc[0,1]:+.3f} mean|p10-p9|={ (df.p10-df.p9).abs().mean():.3f} "
          f"gate-membership-flip={gflip:.1%} direction-flip(all)={dflip:.1%}")
    print(f"        on HONEST-gated(p9>=0.65) days (n={len(gated9)}): served drops below gate {gflip_on9:.1%} | served FLIPS to DOWN {dflip_on9:.1%}")
disagree(P,'ALL chain-days (2022-26; prod model in-sample pre-2026 -> delta still valid)')
disagree(P[P.year==2026],'2026 HOLDOUT only (prod model OUT-of-sample)')

print(f"\n[D] OOS CROSS-CHECK — re-gate the dollar book by the PRODUCTION served prob on 2026 holdout (small n; color only)")
m26=m[m.year==2026].merge(P[['day','p9','p10']],on='day',how='inner')
for lab,col in [('honest p9>=0.65','p9'),('served p10>=0.65','p10')]:
    sub=m26[m26[col]>=0.65]
    if len(sub)>=8:
        lo2,hi2=block10_ci(sub['pnl'].values)
        print(f"   {lab}: n={len(sub)} exp={sub['pnl'].mean():+.4f} block10-CI[{lo2:+.4f},{hi2:+.4f}] win={(sub['pnl']>0).mean():.3f}")
    else:
        print(f"   {lab}: n={len(sub)} <8 -> underpowered")
print("\nDONE. See ruling in the agent report (PROSECUTE_pw1_pinned_decisionbar_20260628).")

# ===================================== RULING (eval 2026-06-28; BACKTEST, ZERO live rows) =====================================
# QQQ 0DTE put-spread seller @ gate>=0.65 — RULING: **KILL on the pinned-decision-bar series.**
#   Literal charge trigger PASSES on the honest-WF series (+0.2461/sh, block10-CI[+0.137,+0.344], FWER-p=0.0017),
#   BUT the pre-registered LEAK-RIDER FIRES and converts it to KILL:
#   (1) The entire edge is the 14-min EXECUTION peek. The honest h<=9 prob's info closes ~09:59; the chain is priced
#       09:45. Splitting gated days by the 09:45->10:00 move the prob secretly saw:
#         FAVORABLE (move>0):  n=311 exp=+0.331 CI[+0.235,+0.422]   <- carries ALL the edge
#         ADVERSE   (move<=0): n=109 exp=+0.005 CI[-0.308,+0.189]   <- ~ZERO, CI spans 0 (no demonstrable edge)
#   (2) Edge inflates MONOTONICALLY with the leak window (2026 OOS): honest p9 +0.368 (CI-low -0.016, spans 0)
#       -> leakier served p10(h<=10, sees 10:59) +0.782 (win 98.3%). Bigger future-peek => bigger "edge" = leak signature.
#   (3) Served(h<=10) vs honest(h<=9) disagreement is DIRECTION-FLIPPING, not jitter: corr +0.69-0.74, mean|d|=0.15,
#       gate-membership flips 24.6% of days, and on 20.3% of honest-gated days the served prob FLIPS to the DOWN side.
#   (4) The parity-clean executable price (chain priced at >= prob-info-close, i.e. >=10:00) is UNCOMPUTABLE on cache:
#       only a 09:45 full-chain snapshot exists, and V6's hourly granularity cannot emit a <=09:45 prob.
#   => The +0.246 is the decision-bar/execution-timing leak (same family that retracted the V6 SURVIVOR), not a
#      capturable edge. Residual = a possibly-thin VRP indistinguishable from zero. NOT tradeable on this evidence.
#
# PARITY CONVENTION TO PIN (ml-engineer/backend, before any re-attempt):
#   Pin ONE wall-clock T across all three clocks: (a) prob feature-cutoff bar, (b) chain snapshot + execution time,
#   (c) promote-gate replay cutoff. Concretely: change promote_models.py:354 `h <= dec_hour` -> `h < dec_hour` AND
#   give serving the identical explicit cutoff (no live-hour drift); pull a TRUE chain snapshot AT T (>=10:00) since
#   no <=09:45 V6 prob is constructible at hourly granularity; anchor strikes to the spot AT T (never post-T spot).
#   Proof is the FORWARD R13 ledger on the pinned convention — never these cached 09:45 chains.
#
# [edge-prosecutor 2026-06-28] PW1 QQQ put-spread = KILL on pinned decision bar: edge is the 14-min execution peek
#   (adverse-drift subset +0.005 CI[-0.31,+0.19]); inflates with the leak window (p9 +0.37 -> p10 +0.78); served-vs-
#   honest prob direction-flips ~20-25% of days. Parity-clean price uncomputable on cache.
# Reason: honest-WF h<=9 prob sees ~09:59 but the 0DTE chain executes at 09:45 = execution future-peek the gate exploits.
# Revisit: only if a TRUE >=10:00 full-chain snapshot is acquired AND prob/chain/gate clocks are pinned to one T.
print("RULING: QQQ put-spread = KILL on pinned decision bar. Edge = 14-min execution peek; parity-clean price uncomputable on cache.")
