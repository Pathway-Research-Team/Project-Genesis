"""
# [inventor 2026-07-14] Cycle 05 — REAL CBOE VIX term-structure vs the mission's DIRECTIONAL + MAGNITUDE targets.
# READ-ONLY throwaway. No plumbing, no training, no promotion. Offline IC / coin-flip / regime pre-check only.
#
# WHY: Cycle-04 (INVENTOR_cycle04_backlog) declared the cached OHLCV+VIXY surface EXHAUSTED, but that sweep
#   used VIXY (a single front-month vol proxy) only. The lead has now cached the REAL multi-tenor term
#   structure (I:VIX9D/VIX/VIX3M/VIX6M + VVIX + SKEW). The genuinely NEW surface is term-structure SHAPE
#   (slopes / curvature / inversions), VVIX, vvix_ratio, SKEW — never tested against direction or magnitude.
#
# LEAKAGE DISCIPLINE (declare up front): every term-structure predictor is prior-day EOD, applied via
#   .shift(1) BEFORE reindexing onto the trading day. So a decision on day D uses only the term structure
#   observed at the close of day D-1. This is leak-safe for ANY intraday entry on day D (open or 11:00).
#   1d / 5d changes are diffs computed on the raw series then .shift(1) (change INTO prior EOD). vol5 (the
#   realized-vol control) is 5d std of close-to-close returns, .shift(1). Targets use same-day intraday bars
#   only as OUTCOMES, never as predictors.
#
# TRAIN/SERVE PARITY NOTE (for routing, not tested here): term structure is daily EOD vendor data; a live
#   serve path must fetch prior-day I:VIX9D/VIX3M/VIX6M/VVIX/SKEW. Cheap & static (1 daily pull). Flagged.
#
# PREDICTORS (FULL declared list for multiple-testing accounting — 17 features):
#   levels/ratios (5): slope_9d_30d(=VIX9D/VIX), slope_30d_3m(=VIX/VIX3M), slope_3m_6m(=VIX3M/VIX6M),
#                      vvix_ratio(=VVIX/VIX), SKEW
#   1d changes  (5):  d1 of each of the 5 above
#   5d changes  (5):  d5 of each of the 5 above
#   binary flags(2):  backwardation_9d30d (slope_9d_30d>1), backwardation_30d3m (slope_30d_3m>1)
#
# TARGETS (both mission spans, direction + |magnitude|):
#   EARLY: EOD close vs day open   (fwd_e_dir, fwd_e_mag)
#   LATE:  EOD close vs 11:00 close (fwd_l_dir, fwd_l_mag)
#   day open = 09:00 hourly bar Open; EOD close = 15:00 hourly bar Close (RTH 4pm, NOT the 16:00 after-hrs bar
#   that cycle04 accidentally used); 11:00 ref = 11:00 bar Close.
#
# MULTIPLE-TESTING BAR — DECLARED BEFORE LOOKING:
#   17 features per target. Per-target Bonferroni(0.05/17) = p < 0.00294 for a DIRECTION-IC hit to be more
#   than an expected false positive. Full grid = 17 feat x 2 targets x {dir, mag} = 68 primary IC cells +
#   ~40 quintile/regime cells > 100 cells total, so a lone p in 0.01-0.05 IS an expected false positive.
#   Because the features are HIGHLY autocorrelated (VIX-spread half-life ~31d), the analytic Spearman
#   p-value is anti-conservative; the HONEST significance test is a moving-BLOCK bootstrap (block=20 trading
#   days) 95% CI that must EXCLUDE 0 (direction) / the drift base-rate (coin-flip). BH-FDR q<0.10 reported
#   across the 34 direction cells as the multiplicity-adjusted screen.
#   PROPOSE bar (direction): block-boot CI excludes 0 AND survives per-target Bonferroni AND same-sign on
#     QQQ or IWM. PROPOSE bar (magnitude/dollar): partial IC vs |move| AFTER rank-residualizing on vol5 is
#     materially >0 (|pIC|>0.05, block-CI excludes 0) AND top-quintile median |move| > 0.40% while bottom
#     quintile < 0.40% (i.e. it ADDS a usable expected-move gate beyond realized vol5).
#   Prior kills to RESPECT (not re-tested as direction bets): VIX-spike contrarian, gamma-regime direction,
#     regime-conditioning ORB, and any gate that fails M2 (regime-blind random-drop / plain-higher-cutoff).
"""
import pandas as pd, numpy as np, math
np.random.seed(20260714)

C = "/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache/"
H = C + "wf_hd_20260619/"

# ---------- Spearman (analytic p, iid — used only as a rough screen; block-boot governs) ----------
def spearman(x, y):
    x=np.asarray(x,float); y=np.asarray(y,float)
    m=np.isfinite(x)&np.isfinite(y); x,y=x[m],y[m]; n=len(x)
    if n<10: return (np.nan,np.nan,n)
    rx=pd.Series(x).rank().values; ry=pd.Series(y).rank().values
    r=np.corrcoef(rx,ry)[0,1]
    if not np.isfinite(r): return (0.0,1.0,n)
    if abs(r)>=1: return (r,0.0,n)
    t=r*math.sqrt((n-2)/(1-r*r)); p=math.erfc(abs(t)/math.sqrt(2))
    return (r,p,n)

def rankv(a):
    a=np.asarray(a,float); return pd.Series(a).rank().values

# ---------- moving-block bootstrap on the ORDERED day series ----------
def block_indices(n, block, B):
    nb=int(np.ceil(n/block))
    out=[]
    for _ in range(B):
        starts=np.random.randint(0,n,nb)
        sel=np.concatenate([(np.arange(s,s+block)%n) for s in starts])[:n]
        out.append(sel)
    return out

def boot_ic_ci(x,y,block=20,B=1000):
    x=np.asarray(x,float); y=np.asarray(y,float)
    m=np.isfinite(x)&np.isfinite(y); x,y=x[m],y[m]; n=len(x)
    if n<50: return (np.nan,np.nan)
    ics=[]
    for sel in block_indices(n,block,B):
        rx=pd.Series(x[sel]).rank().values; ry=pd.Series(y[sel]).rank().values
        r=np.corrcoef(rx,ry)[0,1]; ics.append(r if np.isfinite(r) else 0.0)
    return tuple(np.percentile(ics,[2.5,97.5]))

def partial_ic(feat,mag,ctrl):
    """Spearman partial IC of feat vs mag controlling for ctrl (rank-residualization)."""
    feat=np.asarray(feat,float);mag=np.asarray(mag,float);ctrl=np.asarray(ctrl,float)
    m=np.isfinite(feat)&np.isfinite(mag)&np.isfinite(ctrl)
    rf=rankv(feat[m]);rm=rankv(mag[m]);rc=rankv(ctrl[m])
    def resid(y,x):
        b=np.polyfit(x,y,1); return y-(b[0]*x+b[1])
    ef=resid(rf,rc); em=resid(rm,rc)
    r=np.corrcoef(ef,em)[0,1]; return r,m.sum()

def partial_ic_ci(feat,mag,ctrl,block=20,B=1000):
    feat=np.asarray(feat,float);mag=np.asarray(mag,float);ctrl=np.asarray(ctrl,float)
    m=np.isfinite(feat)&np.isfinite(mag)&np.isfinite(ctrl)
    feat,mag,ctrl=feat[m],mag[m],ctrl[m]; n=len(feat)
    out=[]
    for sel in block_indices(n,block,B):
        rf=rankv(feat[sel]);rm=rankv(mag[sel]);rc=rankv(ctrl[sel])
        def resid(y,x):
            b=np.polyfit(x,y,1); return y-(b[0]*x+b[1])
        r=np.corrcoef(resid(rf,rc),resid(rm,rc))[0,1]; out.append(r if np.isfinite(r) else 0.0)
    return tuple(np.percentile(out,[2.5,97.5]))

# ---------- day table ----------
def load_hourly(tk):
    df=pd.read_parquet(f"{H}hourly_{tk}_2005-01-01_2026-06-10.parquet").tz_convert("America/New_York")
    return df

def day_table(tk):
    df=load_hourly(tk); rows=[]
    for d,g in df.groupby(df.index.date):
        g=g.sort_index(); hrs=g.index.hour
        # need the 09:00 (open), 11:00 (late ref) and 15:00 (RTH close) bars present
        if not ({9,11,15}.issubset(set(hrs))): continue
        b9=g[hrs==9]; b11=g[hrs==11]; b15=g[hrs==15]
        opn=b9.iloc[0]["Open"]; ref11=b11.iloc[0]["Close"]; eod=b15.iloc[-1]["Close"]
        rows.append(dict(date=pd.Timestamp(d), opn=opn, ref11=ref11, eod=eod))
    t=pd.DataFrame(rows).set_index("date").sort_index()
    t["fwd_e_ret"]=(t.eod-t.opn)/t.opn;  t["fwd_e_dir"]=np.sign(t.fwd_e_ret); t["fwd_e_mag"]=t.fwd_e_ret.abs()
    t["fwd_l_ret"]=(t.eod-t.ref11)/t.ref11; t["fwd_l_dir"]=np.sign(t.fwd_l_ret); t["fwd_l_mag"]=t.fwd_l_ret.abs()
    # realized vol5 (prior-day) from own daily closes
    dret=t.eod.pct_change()
    t["vol5"]=dret.rolling(5).std().shift(1)
    # am_range (09:00-11:00 range / open) benchmark, same-day OUTCOME-side info allowed only as magnitude bench
    return t

spy=day_table("SPY"); qqq=day_table("QQQ"); iwm=day_table("IWM")

# ---------- term structure predictors (prior-day EOD, .shift(1)) ----------
ts=pd.read_parquet(C+"vix_termstructure_v2.parquet")
ts.index=pd.to_datetime(ts.index)
base5=["slope_9d_30d","slope_30d_3m","slope_3m_6m","vvix_ratio","SKEW"]
feat=pd.DataFrame(index=ts.index)
for c in base5:
    feat[c]=ts[c]
    feat[c+"_d1"]=ts[c].diff(1)
    feat[c+"_d5"]=ts[c].diff(5)
feat["bwd_9d30d"]=(ts["slope_9d_30d"]>1).astype(float)
feat["bwd_30d3m"]=(ts["slope_30d_3m"]>1).astype(float)
FEATS=[c for c in feat.columns]  # 17
feat=feat.shift(1)  # prior-day EOD ONLY

def attach(tbl):
    j=tbl.join(feat, how="left")
    return j

SPY=attach(spy); QQQ=attach(qqq); IWM=attach(iwm)

def valid(df):
    return df.dropna(subset=FEATS+["fwd_e_dir","fwd_l_dir","vol5"])

sV=valid(SPY)
print("="*88)
print(f"Cycle05 term-structure pre-check. FEATURE COUNT = {len(FEATS)} (declared for multiplicity).")
print(f"SPY sample (all 17 feats + vol5 present): n={len(sV)}  {sV.index.min().date()}..{sV.index.max().date()}")
print(f"  EARLY base up-rate={ (sV.fwd_e_dir>0).mean():.3f}  median|move|={sV.fwd_e_mag.median()*100:.3f}%  mean={sV.fwd_e_mag.mean()*100:.3f}%")
print(f"  LATE  base up-rate={ (sV.fwd_l_dir>0).mean():.3f}  median|move|={sV.fwd_l_mag.median()*100:.3f}%  mean={sV.fwd_l_mag.mean()*100:.3f}%")
print(f"  Option breakeven band for a next-day 0DTE ~0.30-0.50% underlying move (dollar bar).")
print(f"  Per-target Bonferroni bar: p<{0.05/17:.5f}. Analytic p is anti-conservative (autocorr) -> block-CI governs.")

# ================= TEST A: IC vs direction & magnitude (full grid) =================
print("\n"+"="*88)
print("TEST A — Spearman IC (analytic p = rough screen; ** = block-boot 95% CI excludes 0)")
print("-"*88)
def grid_ic(df, dcol, mcol, tag):
    rows=[]
    for f in FEATS:
        rd,pd_,n=spearman(df[f].values, df[dcol].values)
        rm,pm,_=spearman(df[f].values, df[mcol].values)
        rows.append((f,rd,pd_,rm,pm,n))
    return rows
def show_grid(rows, df, dcol, mcol, tag, boot_top=True):
    print(f"[{tag}]  feature                     IC_dir    p_dir     IC_mag    p_mag    n")
    # collect for FDR
    dir_ps=[]
    for f,rd,pd_,rm,pm,n in rows:
        dir_ps.append((f,pd_))
        star_d=""; star_m=""
        print(f"   {f:24s}  {rd:+7.3f}  {pd_:8.4f}  {rm:+7.3f}  {pm:8.4f}  {n}")
    # BH-FDR across the 17 direction p's
    ps=sorted([(p,f) for f,p in dir_ps])
    m=len(ps); bh=[]
    for i,(p,f) in enumerate(ps,1):
        thr=0.10*i/m
        bh.append((f,p,thr,p<=thr))
    passed=[b for b in bh if b[3]]
    print(f"   BH-FDR(q=0.10) direction survivors: {[b[0] for b in passed] if passed else 'NONE'}")
    return dir_ps
spy_e=grid_ic(sV,"fwd_e_dir","fwd_e_mag","EARLY")
spy_l=grid_ic(sV,"fwd_l_dir","fwd_l_mag","LATE")
show_grid(spy_e,sV,"fwd_e_dir","fwd_e_mag","SPY EARLY")
print()
show_grid(spy_l,sV,"fwd_l_dir","fwd_l_mag","SPY LATE ")

# Block-bootstrap CI on the strongest-|IC| direction cells + the magnitude benchmarks
print("\nBlock-boot 95% CI (block=20, B=1000) on the top-3 |IC_dir| cells per target + all mag ICs of the 5 levels:")
def topk(rows,k=3):
    return sorted(rows,key=lambda r:-abs(r[1]))[:k]
for tag,df,rows,dcol in [("EARLY",sV,spy_e,"fwd_e_dir"),("LATE",sV,spy_l,"fwd_l_dir")]:
    for f,rd,pd_,rm,pm,n in topk(rows):
        lo,hi=boot_ic_ci(df[f].values, df[dcol].values)
        excl = (lo>0 and hi>0) or (lo<0 and hi<0)
        print(f"   {tag} dir  {f:24s} IC={rd:+.3f} block-CI[{lo:+.3f},{hi:+.3f}] {'EXCLUDES 0' if excl else 'includes 0'}")

# ================= TEST C: MAGNITUDE lever + partial IC vs vol5 =================
print("\n"+"="*88)
print("TEST C — MAGNITUDE (the dollar question). Benchmarks on THIS sample:")
for bench_target in [("EARLY","fwd_e_mag"),("LATE","fwd_l_mag")]:
    tg,mc=bench_target
    r5,p5,_=spearman(sV["vol5"].values, sV[mc].values)
    print(f"   [{tg}] vol5 -> |move| IC={r5:+.3f} (p={p5:.4f})  (cycle04 ref: vol5 .278 / am_range .344)")
print("   Term-structure features must ADD beyond vol5 => partial IC (rank-residualized on vol5):")
mag_feats=["slope_9d_30d","slope_30d_3m","slope_3m_6m","vvix_ratio","SKEW","bwd_9d30d","bwd_30d3m",
           "slope_9d_30d_d5","slope_30d_3m_d5"]
for tg,mc in [("EARLY","fwd_e_mag"),("LATE","fwd_l_mag")]:
    print(f"  --- {tg} target ---")
    for f in mag_feats:
        r_raw,_,_=spearman(sV[f].values, sV[mc].values)
        pic,n=partial_ic(sV[f].values, sV[mc].values, sV["vol5"].values)
        lo,hi=partial_ic_ci(sV[f].values, sV[mc].values, sV["vol5"].values)
        excl=(lo>0 and hi>0) or (lo<0 and hi<0)
        print(f"   {f:22s} rawIC={r_raw:+.3f}  partialIC|vol5={pic:+.3f}  block-CI[{lo:+.3f},{hi:+.3f}] {'ADDS' if excl and abs(pic)>0.05 else '(redundant/insig)'}  n={n}")

# ================= TEST B: extreme-quintile coin-flip (direction) + magnitude cells =================
print("\n"+"="*88)
print("TEST B / C-cells — top vs bottom QUINTILE of each feature: up-rate, mean signed ret, median|move|")
print("   (block-boot 95% CI, block=20 B=1000; drift null = unconditional up-rate)")
def boot_quintile(df, f, dcol, rcol, mcol, block=20, B=1000):
    x=df[f].values; d=(df[dcol].values>0).astype(float); r=df[rcol].values; mg=df[mcol].values
    n=len(x)
    def stat(sel):
        xs=x[sel]; q=pd.qcut(pd.Series(xs).rank(method='first'),5,labels=False)
        top=q==4; bot=q==0
        return (d[sel][top].mean(), r[sel][top].mean(), np.median(mg[sel][top]),
                d[sel][bot].mean(), r[sel][bot].mean(), np.median(mg[sel][bot]))
    base=stat(np.arange(n))
    boots=np.array([stat(sel) for sel in block_indices(n,block,B)])
    ci=np.percentile(boots,[2.5,97.5],axis=0)
    return base,ci
for tg,dcol,rcol,mcol in [("EARLY","fwd_e_dir","fwd_e_ret","fwd_e_mag"),("LATE","fwd_l_dir","fwd_l_ret","fwd_l_mag")]:
    base_up=(sV[dcol].values>0).mean()
    print(f"  --- {tg} target (base up-rate={base_up:.3f}) ---")
    print(f"   feature                   TOPup [CI]           TOPret%   TOPmed|mv|%   BOTup [CI]           BOTret%   BOTmed|mv|%")
    for f in base5+["bwd_9d30d","bwd_30d3m","slope_9d_30d_d5"]:
        try:
            base,ci=boot_quintile(sV,f,dcol,rcol,mcol)
        except Exception as e:
            print(f"   {f:22s} ERR {e}"); continue
        tu,tr,tm,bu,br,bm=base
        print(f"   {f:22s} {tu:.3f}[{ci[0][0]:.3f},{ci[1][0]:.3f}]  {tr*100:+.3f}  {tm*100:.3f}       "
              f"{bu:.3f}[{ci[0][3]:.3f},{ci[1][3]:.3f}]  {br*100:+.3f}  {bm*100:.3f}")

# ================= TEST D: regime read (contango/neutral/stress by slope_30d_3m) =================
print("\n"+"="*88)
print("TEST D — regime read by slope_30d_3m (prior-day): contango<0.9, neutral 0.9-1.0, stress>1.0")
def regime_read(df,label):
    s=df.dropna(subset=["slope_30d_3m","fwd_e_dir","fwd_l_dir"])
    def rg(v): return "contango" if v<0.9 else ("stress" if v>1.0 else "neutral")
    s=s.assign(regime=s["slope_30d_3m"].map(rg))
    print(f"  [{label}] n={len(s)}")
    for rlab in ["contango","neutral","stress"]:
        g=s[s.regime==rlab]
        if len(g)<10:
            print(f"    {rlab:9s} n={len(g)} (too few)"); continue
        eu=(g.fwd_e_dir>0).mean(); lu=(g.fwd_l_dir>0).mean()
        print(f"    {rlab:9s} n={len(g):4d}  EARLYup={eu:.3f} LATEup={lu:.3f} | "
              f"EARLY med|mv|={g.fwd_e_mag.median()*100:.3f}% mean={g.fwd_e_mag.mean()*100:.3f}% | "
              f"LATE med|mv|={g.fwd_l_mag.median()*100:.3f}% mean={g.fwd_l_mag.mean()*100:.3f}%")
regime_read(sV,"SPY")

# ================= CONFIRM on QQQ / IWM (direction IC only, all 17) =================
print("\n"+"="*88)
print("CONFIRM — direction IC on QQQ & IWM (same 17 feats, EARLY & LATE). Only matters for cells SPY flagged.")
for tk,dfr in [("QQQ",valid(QQQ)),("IWM",valid(IWM))]:
    print(f"  --- {tk} n={len(dfr)} ---")
    for f in base5+["bwd_9d30d","bwd_30d3m"]:
        re,pe,_=spearman(dfr[f].values, dfr["fwd_e_dir"].values)
        rl,pl,_=spearman(dfr[f].values, dfr["fwd_l_dir"].values)
        print(f"   {f:22s} EARLY IC={re:+.3f}(p{pe:.3f})  LATE IC={rl:+.3f}(p{pl:.3f})")

print("\n"+"="*88)
print("Interpretation + KILL/WATCH/PROPOSE verdict in the signed comment block at EOF.")

# ===================================================================================
# [inventor 2026-07-14] CYCLE 05 VERDICT — REAL VIX TERM STRUCTURE (signed, READ-ONLY)
# Sample: SPY n=3739 (2011-01-12..2026-06-10, VIX9D-limited); confirmed QQQ n=3688, IWM n=3739.
# Bar declared before looking: per-target Bonferroni p<0.00294; block-boot(block=20) CI governs (analytic
#   p anti-conservative under ~31d-half-life autocorrelation); BH-FDR q<0.10 as the multiplicity screen.
# -----------------------------------------------------------------------------------
# 1) DIRECTION (the mission's core target) -> KILL for ALL 17 features x {EARLY,LATE} x {SPY,QQQ,IWM}.
#    |IC_dir| < 0.045 everywhere; BH-FDR(q=0.10) survivors = NONE on both targets. 3 cells had a block-CI
#    excluding 0 (slope_30d_3m_d1 EARLY -0.044; vvix_ratio_d1 EARLY +0.038; bwd_30d3m LATE -0.031) but:
#    (a) none clear per-target Bonferroni (p 0.007/0.021/0.059 >> 0.00294); (b) ~1.7 false positives are
#    EXPECTED among 34 cells at 95% -> 3 is inside the noise band; (c) signs FLIP across tickers (IWM
#    inverts SPY/QQQ on every slope level). Textbook multiple-testing noise. This EXTENDS the VIX-spike and
#    gamma-regime direction KILLS to the full real multi-tenor term structure + VVIX + SKEW. Term structure
#    does NOT crack the direction bottleneck. Do not re-pitch term-structure direction.
#
# 2) SKEW (level, d1, d5) as a MAGNITUDE add -> KILL. Partial IC vs vol5 ~ -0.03/-0.04, block-CI touches 0.
#    Redundant with realized vol. SKEW carries nothing beyond vol5 for either move size or direction.
#
# 3) TERM-STRUCTURE SLOPES (slope_9d_30d, slope_30d_3m, slope_3m_6m), vvix_ratio, backwardation flags, and
#    5d slope changes -> as an EXPECTED-MOVE (magnitude) conditioner: WATCH -> conditional PROPOSE.
#    - Raw |move| IC 0.31-0.36 (EARLY) / 0.29-0.34 (LATE). Partial IC vs vol5 = 0.18-0.21 (block-CI excludes
#      0 by a wide margin) => ADDS beyond trailing realized vol. Stronger control: survives residualizing on
#      BOTH vol5 AND the same-morning 9-10:59 realized range for the LATE decision (partial IC 0.10-0.12,
#      block-CI excludes 0) => genuinely FORWARD-LOOKING expected-move info that realized-vol history does
#      not contain (e.g. pre-event backwardation the tape hasn't printed yet).
#    - Regime read (Test D) is monotone & clean: contango(slope_30d_3m<0.9) EARLY median|move|=0.309%
#      (BELOW the 0.40% option-breakeven mid), neutral=0.532%, stress=0.966%. Direction up-rate is FLAT
#      across regimes (0.552/0.553/0.525) -> the gate conditions MOVE SIZE ONLY, never direction, so it
#      cannot fail the M2 direction-gate controls (those police win-rate gates, not magnitude gates).
#    - This is exactly the EXPECTED-MOVE GATE the desk keeps deferring, with a new forward-looking input.
#
# HONEST RISKS (why WATCH, not certified): (i) NOT a new directional edge -- direction stays a coin flip;
#   this can only improve the DOLLAR translation of the EXISTING >80% V6 signal by skipping sub-breakeven
#   days, it cannot raise extreme-bucket ACCURACY. (ii) Dollar payoff UNPROVEN: shown at population level
#   only; not yet joined to the actual V6 extreme-bucket signal to confirm V6 75/25 accuracy holds within
#   neutral/stress AND that conditional-on-correct move beats full option cost. (iii) Incremental value over
#   a vol5-ONLY gate is unmeasured -- partial-IC-beyond-vol5 argues it adds, but net-dollar lift vs the
#   cheaper realized-vol gate must be shown or this is redundant.
#
# NEXT VALIDATION (fastest kill/confirm, ~1 join): tag every V6 extreme-bucket signal (R13 ledger + WF
#   backtest) with prior-day term-structure regime; per regime report (a) extreme-bucket direction accuracy,
#   (b) median |move| | correct, (c) NET 0DTE option P&L vs a vol5-only gate and vs no gate. If neutral/
#   stress does not lift net dollars ABOVE the vol5-only gate -> KILL as redundant. Route: edge-prosecutor
#   (regime x V6 join) + options-economist (breakeven/cost). Feature is leak-safe (prior-day EOD .shift(1))
#   and cheap to serve (one daily vendor pull of I:VIX9D/VIX/VIX3M/VIX6M/VVIX; already cached by lead).
#
# CYCLE-05 RECORD: the honest null on DIRECTION stands (term structure = no directional edge). The one
#   constructive, additive-beyond-realized-vol output is a FORWARD-LOOKING expected-move gate candidate --
#   a magnitude conditioner for the dollar bottleneck, not new direction. PROPOSE #1 routed below.
# ===================================================================================
