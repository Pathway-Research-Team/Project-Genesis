# [edge-prosecutor 2026-07-14] Prosecute P-C05-1: magnitude-only expected-move gate from prior-day VIX term structure on the V6 extreme-bucket 0DTE trade.
# Reason: try to KILL the gate before it reaches serving -- it must beat (a) a regime-blind random-drop null at matched drop fraction, (b) a plain vol5-quantile gate at matched population, with (c) day-clustered CIs. M1/M2 controls apply.
# Revisit: only if a longer honest multi-year WF pred set (not just the 2026 holdout) or real per-day 0DTE bid/ask chains become available -- current caches are one calm partial year + a median cost snapshot.
#
# ============================ PRE-REGISTERED VERDICT RULE (written BEFORE any numbers) ============================
# GREENLIGHT  iff the TERM-STRUCTURE gate's NET DOLLARS beat BOTH:
#     (1) the regime-blind random-drop null at matched drop fraction (term net-$ > null 95th pct), AND
#     (2) the plain vol5-only gate at matched population,
#   on >= 2/3 tickers, with day-clustered (block) bootstrap CI on net-$ EXCLUDING 0.
# KILL         iff the term gate is redundant (does not beat vol5) OR indistinguishable from random-drop (population shrinkage, not regime signal) -- i.e. fails the GREENLIGHT rule for a substantive reason.
# INSUFFICIENT-POWER iff neither can be established because the day-clustered CI is too wide (bins too thin) to distinguish the gates -- reported honestly, not spun as a pass.
# ==================================================================================================================
#
# Decision-bar semantics (verified from hourly bars, this run):
#   EARLY  de-leaked label = close-vs-DAY-OPEN (Target A, 94% reconstruct); honest tradeable entry = 10:00 ET bar Open
#          (gate promote_models.py:78 DECISION_HOURS['early']=10). NOTE: label anchored at OPEN, not 10:00 -> label-accuracy
#          (~85%) OVERSTATES the fraction of honest-10:00-entry trades that are dollar-positive (open->close sign disagrees
#          with 10:00->close sign ~17% of days). This is the V6-kill slippage; we report BOTH.
#   LATE   de-leaked label = close-vs-11:00 (Target B, 81% reconstruct); gate DECISION_HOURS['late']=14 -> honest entry 15:00
#          (matches live ledger generated_et=15:00). Honest 15:00->close median |move| = 0.185% = sub-breakeven in ALL regimes.
#          LATE is reported as SECONDARY with an explicit label-anchor-vs-honest-entry provenance flag.
#
# Provenance bound: de-leaked pred caches span ONLY 2026-01-02..06-10 (110 days x 3 tickers = 330 rows). This is ONE calm,
#   contango-dominated partial year. "Per-year stability" is IMPOSSIBLE; we substitute per-MONTH stability and say so.
#
# NOT imported by serving/training. Throwaway prosecution. Run: ml/venv_theta/bin/python ml/experiments/PROSECUTE_c05_expectedmove_gate_20260714.py

import os, numpy as np, pandas as pd
CACHE=os.path.join(os.path.dirname(os.path.abspath(__file__)),'.cache')
RNG=np.random.default_rng(42)
pd.set_option('display.width',220); pd.set_option('display.max_columns',40)

# ---- documented cost-wedge assumptions (cost_wedge_buyside_20260623.py -> cost_wedge_breakeven_20260623.parquet) ----
# 0DTE ATM: breakeven underlying move %, round-trip spread % of premium. Median VIX-level (IV proxy) at snapshot.
BKEV0={'SPY':0.20,'QQQ':0.37,'IWM':0.32}       # breakeven_underlying_move_pct, 0DTE ATM
SPREAD0={'SPY':1.2,'QQQ':4.0,'IWM':3.7}         # rt_spread_pct of premium, 0DTE ATM (used as extra option-return drag)
IV_SNAP={'SPY':15.4,'QQQ':26.6,'IWM':23.3}      # snapshot ATM IV -> maps VIX level to a ticker breakeven scale
UND_COST=0.05                                    # underlying-proxy round-trip cost, 5bp (lab standard share proxy)

def hourly(tk):
    h=pd.read_parquet(os.path.join(CACHE,'wf_hd_20260619',f'hourly_{tk}_2005-01-01_2026-06-10.parquet'))
    h.index=pd.to_datetime(h.index); ny=h.index.tz_convert('America/New_York')
    return h.assign(d=ny.date.astype('datetime64[ns]'),hr=ny.hour)
def barval(h,d,hr,col):
    s=h.loc[(h.d==d)&(h.hr==hr),col]; return float(s.iloc[0]) if len(s) else np.nan

# ---- term structure (prior-day EOD) + VIX level (prior day) ----
ts=pd.read_parquet(os.path.join(CACHE,'vix_termstructure_v2.parquet')); ts.index=pd.to_datetime(ts.index)
tsf=ts.shift(1)

# ---- daily bars for vol5 (competing gate), prior-day realized ----
def vol5(tk):
    d=pd.read_parquet(os.path.join(CACHE,f'daily_{tk}_2018_2026.parquet')).copy()
    d.index=pd.to_datetime(d.index); d=d.sort_index()
    r=d['Close'].pct_change()
    return (r.rolling(5).std()*100).shift(1)   # prior-day 5d realized vol %, no lookahead

def build(session):
    fn='v6_preds_early_deleaked.parquet' if session=='early' else 'v6_preds_late_deleaked.parquet'
    entry_hr=10 if session=='early' else 15
    df=pd.read_parquet(os.path.join(CACHE,fn)); df['day']=pd.to_datetime(df['day'])
    out=[]
    for tk in ['SPY','QQQ','IWM']:
        h=hourly(tk); v5=vol5(tk); g=df[df.ticker==tk]
        for _,r in g.iterrows():
            d=r['day']; e=barval(h,d,entry_hr,'Open'); cl=barval(h,d,15,'Close')
            if not (e==e and cl==cl): continue
            sl=tsf['slope_30d_3m'].get(d,np.nan); vix=tsf['VIX'].get(d,np.nan); vv=v5.get(d,np.nan)
            signed=r['pred_dir']*(cl-e)/e*100.0     # honest signed underlying % move (enter@decision, exit@close)
            out.append(dict(session=session,ticker=tk,day=d,prob=r['prob'],pred=r['pred_dir'],label=r['label'],
                highconf=bool(r['highconf']),entry=e,close=cl,signed=signed,mv_abs=abs(cl-e)/e*100.0,
                slope=sl,vix=vix,vol5=vv,
                label_correct=int(((r['pred_dir']==1)and(r['label']==1))or((r['pred_dir']==-1)and(r['label']==0))),
                honest_win=int(signed>0)))
    X=pd.DataFrame(out)
    X['regime']=pd.cut(X['slope'],[-9,0.9,1.0,9],labels=['contango','neutral','stress'])
    return X

def day_block_ci(dfsub, valcol, iters=2000):
    """day-clustered bootstrap mean CI. resample DAYS with replacement; a day carries all its rows."""
    if len(dfsub)==0: return (np.nan,np.nan,np.nan,0)
    days=dfsub['day'].unique(); groups={d:dfsub.loc[dfsub.day==d,valcol].values for d in days}
    means=np.empty(iters)
    for i in range(iters):
        pick=RNG.choice(days,size=len(days),replace=True)
        vals=np.concatenate([groups[d] for d in pick])
        means[i]=vals.mean()
    return (dfsub[valcol].mean(), np.percentile(means,2.5), np.percentile(means,97.5), len(dfsub))

def acc_ci(dfsub, iters=2000):
    return day_block_ci(dfsub,'label_correct',iters)

# option-return proxy (FRAGILE -- modeled, no per-day bid/ask in cache): bought ATM 0DTE by pred_dir.
# breakeven scales with prior-day IV (VIX level): bkev_i = base * (VIX_prior / IV_snap). Convex payoff per $ premium:
#   ret = max( signed_move / bkev - 1, -1 ) - spread_drag       (correct big move -> +; small/wrong move -> lose premium)
def opt_ret(df, scaled=True):
    r=[]
    for _,row in df.iterrows():
        base=BKEV0[row.ticker]; spr=SPREAD0[row.ticker]/100.0
        bk = base*(row.vix/IV_SNAP[row.ticker]) if (scaled and row.vix==row.vix) else base
        bk=max(bk,1e-6)
        r.append(max(row.signed/bk - 1.0, -1.0) - spr)
    return np.array(r)

# =================================================================================================================
print("#"*100); print("PROSECUTION P-C05-1  --  expected-move (VIX term-structure) gate on V6 extreme-bucket 0DTE"); print("#"*100)

for session in ['early','late']:
    X=build(session); H=X[X.highconf].copy()   # extreme bucket = the traded bucket
    print("\n"+"="*100); print(f"SESSION={session.upper()}   entry={'10:00' if session=='early' else '15:00 (gate DECISION_HOURS=14; label anchored 11:00 -- FLAG)'}")
    print("="*100)
    print(f"extreme-bucket signals: total={len(H)}  by ticker={H.groupby('ticker').size().to_dict()}")
    print(f"regime DAY counts (unique days): {X.drop_duplicates('day').regime.value_counts().to_dict()}")

    # ---------- PART 1: bin table ----------
    print("\n[PART 1] extreme-bucket bin table (label-acc = model target; honest-win = signed 10:00/15:00->close > 0)")
    rows=[]
    for tk in ['SPY','QQQ','IWM']:
        for reg in ['contango','neutral','stress']:
            s=H[(H.ticker==tk)&(H.regime==reg)]
            if len(s)==0: rows.append(dict(tk=tk,regime=reg,n=0)); continue
            a,alo,ahi,_=acc_ci(s,1000)
            rows.append(dict(tk=tk,regime=reg,n=len(s),lab_acc=round(a,3),acc_lo=round(alo,3),acc_hi=round(ahi,3),
                honest_win=round(s.honest_win.mean(),3),med_mv=round(s.mv_abs.median(),3),mean_mv=round(s.mv_abs.mean(),3),
                frac_gt040=round((s.mv_abs>0.40).mean(),3)))
    print(pd.DataFrame(rows).to_string(index=False))

    # ---------- PART 2: regime-scaled breakeven test (the core methodology attack) ----------
    print("\n[PART 2] fixed-0.40% breakeven is a REGIME-VARYING numerator over a FIXED denominator artifact.")
    print("        honest breakeven scales with prior-day IV (VIX). If median|move|/scaled-breakeven is ~flat, the gate has NO per-trade edge.")
    r2=[]
    for reg in ['contango','neutral','stress']:
        s=H[H.regime==reg]
        if len(s)==0: continue
        # scaled breakeven per row then ticker-agnostic ratio
        bk=np.array([BKEV0[t]*(v/IV_SNAP[t]) for t,v in zip(s.ticker,s.vix)])
        r2.append(dict(regime=reg,n=len(s),med_mv=round(s.mv_abs.median(),3),med_VIXprior=round(s.vix.median(),1),
            med_scaled_bkev=round(np.nanmedian(bk),3),ratio_mv_over_scaledbkev=round(np.nanmedian(s.mv_abs.values/bk),3),
            frac_vs_fixed040=round((s.mv_abs>0.40).mean(),3),frac_vs_scaled=round((s.mv_abs.values>bk).mean(),3)))
    print(pd.DataFrame(r2).to_string(index=False))

    if session=='late':
        print("\n[LATE NOTE] honest 15:00->close median |move| below shows the late 0DTE trade is sub-breakeven in every regime; label-anchor(11:00) != honest entry(15:00). LATE cannot be a dollar edge. Skipping full dollar/control battery for LATE.")
        continue

    # ---------- PART 3 + 4: dollar test + controls (EARLY primary) ----------
    print("\n[PART 3] NET-DOLLAR test per gate (underlying proxy = signed% - 5bp rt cost). Day-block CI. term gate = neutral+stress.")
    def net_und(s): return s['signed']-UND_COST
    def net_opt(s,scaled): 
        v=opt_ret(s,scaled); return pd.Series(v,index=s.index)

    term_days = set(X.loc[X.regime.isin(['neutral','stress']),'day'].unique())
    results={}
    for tk in ['SPY','QQQ','IWM']:
        Ht=H[H.ticker==tk].copy(); Ht['net_und']=net_und(Ht)
        kept_term=Ht[Ht.day.isin(term_days)]
        keep_frac=len(kept_term)/max(len(Ht),1)
        # vol5-only gate matched to term-gate kept COUNT (highest vol5 days)
        order=Ht.sort_values('vol5',ascending=False)
        v5keep_days=[]; cnt=0
        for d in order.drop_duplicates('day').day:
            v5keep_days.append(d); cnt+=len(Ht[Ht.day==d])
            if cnt>=len(kept_term): break
        kept_v5=Ht[Ht.day.isin(v5keep_days)]
        for name,sub in [('no_gate',Ht),('vol5_matched',kept_v5),('term(neu+str)',kept_term)]:
            m,lo,hi,n=day_block_ci(sub,'net_und',2000)
            results[(tk,name)]=(m,lo,hi,n)
        # term+vol5
        both=kept_term[kept_term.day.isin(v5keep_days)]; m,lo,hi,n=day_block_ci(both,'net_und',2000); results[(tk,'term+vol5')]=(m,lo,hi,n)
        # ---- random-drop null matched to term kept count (day-clustered) ----
        alldays=Ht.drop_duplicates('day').day.values; null=[]
        for _ in range(2000):
            perm=RNG.permutation(alldays); chosen=[]; c=0
            for d in perm:
                chosen.append(d); c+=len(Ht[Ht.day==d])
                if c>=len(kept_term): break
            null.append(Ht[Ht.day.isin(chosen)]['net_und'].mean())
        null=np.array(null); term_m=results[(tk,'term(neu+str)')][0]
        p95=np.percentile(null,95)
        results[(tk,'RANDDROP_null_mean')]=(null.mean(),np.percentile(null,2.5),np.percentile(null,97.5),len(kept_term))
        results[(tk,'RANDDROP_p95_vs_term')]=(p95,term_m,term_m>p95,int((null>=term_m).mean()*2000))
        results[(tk,'keep_frac')]=keep_frac
        # option-proxy (fragile): term vs no-gate under fixed and scaled breakeven
        for scaled,tag in [(False,'opt_FIXEDbkev'),(True,'opt_SCALEDbkev')]:
            Ht2=Ht.copy(); Ht2['optr']=opt_ret(Ht2,scaled)
            kt=Ht2[Ht2.day.isin(term_days)]
            results[(tk,f'{tag}_nogate')]=day_block_ci(Ht2,'optr',1500)
            results[(tk,f'{tag}_term')]=day_block_ci(kt,'optr',1500)

    print("\n  underlying-proxy net-$ (mean % per trade, day-block 95% CI):")
    for tk in ['SPY','QQQ','IWM']:
        print(f"   {tk}: keep_frac(term)={results[(tk,'keep_frac')]:.2f}")
        for name in ['no_gate','vol5_matched','term(neu+str)','term+vol5']:
            m,lo,hi,n=results[(tk,name)]; star='  CI-excl-0' if (lo>0 or hi<0) else ''
            print(f"      {name:16s} n={n:3d}  mean={m:+.4f}%  CI[{lo:+.4f},{hi:+.4f}]{star}")
        nm=results[(tk,'RANDDROP_null_mean')]; p95,term_m,beats,_=results[(tk,'RANDDROP_p95_vs_term')]
        print(f"      RAND-DROP null: mean={nm[0]:+.4f}% (matched drop)  null95pct={p95:+.4f}%  term={term_m:+.4f}%  term>null95? {beats}")

    print("\n  option-proxy net return per $premium (FRAGILE -- modeled ATM 0DTE, no per-day bid/ask in cache):")
    for tk in ['SPY','QQQ','IWM']:
        for tag in ['opt_FIXEDbkev','opt_SCALEDbkev']:
            ng=results[(tk,f'{tag}_nogate')]; tm=results[(tk,f'{tag}_term')]
            print(f"      {tk} {tag:16s}: no_gate mean={ng[0]:+.3f} CI[{ng[1]:+.3f},{ng[2]:+.3f}] | term mean={tm[0]:+.3f} CI[{tm[1]:+.3f},{tm[2]:+.3f}]")

    # ---------- monthly stability ----------
    print("\n[PART 4b] monthly stability of term-gate underlying net-$ (only 2026 available; per-year impossible):")
    Hm=H.copy(); Hm['net_und']=Hm['signed']-UND_COST; Hm['mo']=Hm.day.dt.to_period('M').astype(str)
    kt=Hm[Hm.day.isin(term_days)]
    print(kt.groupby('mo').agg(n=('net_und','size'),mean_net=('net_und','mean')).round(4).to_string())

print("\n"+"#"*100)
print("See final verdict block in the agent message. Script self-contained; numbers above are the evidence.")
print("#"*100)
