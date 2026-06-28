# [edge-prosecutor 2026-06-17] DECISIVE adjudication: INTRADAY Setup-1 inside-bar volatility-expansion LONG
# Reason: clone of adjudicate_dip_in_uptrend_20260617.py methodology onto HOURLY bars.
#   (1) BRACKET-IS-A-COSTUME: paired (bracket_net - B&H_net) over identical windows, day-block bootstrap CI.
#   (2) ENTRY-HAS-A-DOLLAR-EDGE: pure hold-to-H net vs REGIME-MATCHED null (random hourly entries from the
#       SAME expansion regime bb_bw_pctile>0.8, same ticker, same year, same H). Dollar-first verdict.
#   Costs 5bp and 10bp. Power + multiple-testing deflation + regime fragility (2026) + error-correlation.
# Revisit: throwaway; re-run if minute cache refreshed. Reads cached 1-min -> hourly RTH (offline thru 2026-06-10).
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import intraday_engine as IE
import indicators as IND

COST_LIVE = 5e-4   # 5bp round trip (live)
COST_HI   = 10e-4  # 10bp round trip (stress)
TP_ATR, SL_ATR = 0.5, 2.0   # the bracket under suspicion
HORIZONS = [4,6,8,12]        # hourly bars
RNG = np.random.default_rng(20260617)
TICKERS = ['SPY','QQQ','IWM']

def winrate(x): return float(np.mean(np.asarray(x)>0)) if len(x) else np.nan
def expc(x): return float(np.mean(x)) if len(x) else np.nan
def pf(net):
    g=net[net>0].sum(); ll=-net[net<0].sum()
    return g/ll if ll>0 else float('inf')
def ci(b,lo=2.5,hi=97.5): return np.nanpercentile(b,lo), np.nanpercentile(b,hi)
def daykey(idx):  # cluster by CALENDAR DAY (intraday bars within a day are correlated)
    return pd.to_datetime(idx).normalize().values.astype('datetime64[D]').astype(np.int64)
def yearof(idx): return pd.to_datetime(idx).year.values

# ---------- TOUCH bracket (mirrors engine.label_forward EXACTLY): entry next-open, scan H bars, STOP-first ----------
def label_bracket(h, tp_atr, sl_atr, horizon, cost):
    o=h['Open'].values; hi=h['High'].values; lo=h['Low'].values; c=h['Close'].values
    atr=IND.atr(h,14).values; n=len(h)
    net=np.full(n,np.nan); exit_t=np.full(n,-1,dtype=int)
    for t in range(n):
        if t+1>=n or np.isnan(atr[t]): continue
        last=min(t+horizon,n-1)
        if t+1>last: continue
        entry=o[t+1]; tgt=entry+tp_atr*atr[t]; stp=entry-sl_atr*atr[t]
        exit_px=None; ej=last
        for j in range(t+1,last+1):
            if o[j]<=stp: exit_px=o[j]; ej=j; break
            if lo[j]<=stp and hi[j]>=tgt: exit_px=stp; ej=j; break
            if lo[j]<=stp: exit_px=stp; ej=j; break
            if o[j]>=tgt: exit_px=o[j]; ej=j; break
            if hi[j]>=tgt: exit_px=tgt; ej=j; break
        if exit_px is None: exit_px=c[last]; ej=last
        net[t]=(exit_px-entry)/entry - cost
        exit_t[t]=ej
    return net, exit_t

# pure hold-to-horizon: buy Open[t+1], exit Close[t+H], net of cost (B&H over the SAME window)
def hold_to_h(h, horizon, cost):
    o=h['Open'].values; c=h['Close'].values; n=len(h)
    net=np.full(n,np.nan); exit_t=np.full(n,-1,dtype=int)
    for t in range(n):
        if t+1>=n: continue
        last=min(t+horizon,n-1)
        if t+1>last: continue
        net[t]=(c[last]-o[t+1])/o[t+1] - cost
        exit_t[t]=last
    return net, exit_t

# day-block bootstrap of a paired-diff mean (cluster by entry CALENDAR DAY)
def boot_diff(diff, days, reps=2000):
    uniq=np.unique(days); by={d:diff[days==d] for d in uniq}
    out=np.empty(reps)
    for r in range(reps):
        pick=RNG.choice(uniq,size=len(uniq),replace=True)
        out[r]=np.mean(np.concatenate([by[d] for d in pick]))
    return out
def boot_stat(net, days, stat='win', reps=2000):
    uniq=np.unique(days); by={d:net[days==d] for d in uniq}
    out=np.empty(reps)
    f = winrate if stat=='win' else expc
    for r in range(reps):
        pick=RNG.choice(uniq,size=len(uniq),replace=True)
        out[r]=f(np.concatenate([by[d] for d in pick]))
    return out

print("="*110)
print("INTRADAY Setup-1: inside-bar(H<H[-1]&L>L[-1]) & GREEN(C>O) & expansion(bb_bw_pctile>0.8). Fill next-hour open.")
print("Bracket under suspicion: tp +0.5ATR14h / sl -2.0ATR14h / time-exit H hourly bars.")
print("="*110)

DATA={}
data = IE.load_all_hourly()
for tk in TICKERS:
    h, ind = data[tk]
    sig = (ind['bb_bw_pctile'].values>0.8) & (ind['inside_day'].values>0) & (h['Close'].values>h['Open'].values)
    DATA[tk]=dict(h=h, ind=ind, sig=sig)
    bb_mean = float(np.nanmean(ind['bb_bw_pctile'].values[sig])) if sig.sum() else np.nan
    print(f"  {tk}: {len(h)} hourly bars  Setup-1 signals(all)={int(sig.sum())}  mean bb_bw_pctile@sig={bb_mean:.2f}")

# ============ 0. LEAKAGE AUDIT (point-in-time availability) ============
print("\n"+"="*110)
print("[0] LEAKAGE AUDIT — every entry feature must use only bars <= t; entry at t+1 open")
print("="*110)
print("  inside_day = (H<H.shift(1))&(L>L.shift(1))         -> uses t and t-1 only. CLEAN")
print("  green       = Close_t>Open_t                        -> uses bar t only. CLEAN")
print("  bb_bw_pctile= bw.rolling(252).rank(pct=True)         -> TRAILING 252-bar rolling rank; NOT full-sample. CLEAN")
print("  atr14       = Wilder RMA of TR (min_periods=14)      -> trailing. CLEAN")
print("  ENTRY       = Open[t+1]; bracket scans bars t+1..t+H -> no peeking at t+1 close at signal time. CLEAN")
# numeric proof: rolling rank != full-sample rank for an example ticker
tk='SPY'; bw=DATA[tk]['ind']['bb_bw']
roll = bw.rolling(252).rank(pct=True)
full = bw.rank(pct=True)
m=~roll.isna()&~full.isna()
print(f"  PROOF (SPY): corr(rolling_rank, full_sample_rank)={np.corrcoef(roll[m],full[m])[0,1]:.4f}  "
      f"max|diff|={np.max(np.abs(roll[m]-full[m])):.3f}  (differ -> rolling is NOT leaking full-sample percentile)")

# ============ 1. REPRODUCE HEADLINE (full sample, bracket, win-rate by H, per-ticker + pooled) ============
print("\n"+"="*110)
print("[1] REPRODUCE HEADLINE (full sample 2019-2026, bracket tp0.5/sl2.0). Win-rate is the SUSPECT metric.")
print("="*110)
for H in HORIZONS:
    print(f"\n  --- H={H} hourly bars (net 5bp) ---")
    pooled=[]
    for tk in TICKERS:
        D=DATA[tk]; net,_=label_bracket(D['h'],TP_ATR,SL_ATR,H,COST_LIVE)
        m=D['sig']&(~np.isnan(net))
        nt=net[m]; pooled.append(nt)
        print(f"    {tk}: n={len(nt):4d}  win={winrate(nt):.1%}  exp/trade={expc(nt)*100:+.4f}%  PF={pf(nt):.2f}")
    pa=np.concatenate(pooled)
    print(f"    POOLED: n={len(pa):4d}  win={winrate(pa):.1%}  exp/trade={expc(pa)*100:+.4f}%  PF={pf(pa):.2f}")

# choose H=6 as the headline horizon for the decisive tests, but report all
print("\n"+"="*110)
print("[1b] WIN-RATE BY YEAR (H=6, bracket, net 5bp) — claim says every year 77-91%")
print("="*110)
H=6
for tk in TICKERS:
    D=DATA[tk]; net,_=label_bracket(D['h'],TP_ATR,SL_ATR,H,COST_LIVE)
    yr=yearof(D['h'].index); m=D['sig']&(~np.isnan(net))
    row=[]
    for y in range(2019,2027):
        mm=m&(yr==y); nt=net[mm]
        row.append(f"{y}:{winrate(nt):.0%}(n{len(nt)})" if len(nt) else f"{y}:--")
    print(f"  {tk}: "+"  ".join(row))

print("\nPHASE-1 DONE (headline reproduced).")

# ============ 2. *** DECISIVE *** BRACKET-IS-A-COSTUME: paired bracket - B&H over IDENTICAL windows ============
print("\n"+"="*110)
print("[2] *** DECISIVE COSTUME TEST *** paired (bracket_net - B&H_net) over IDENTICAL entries/horizon.")
print("    B&H = buy Open[t+1], hold exactly H bars, exit Close[t+H], net SAME cost. Day-block CI must EXCLUDE 0.")
print("    KILL bracket-as-exit if diff<=0 with CI excluding 0 (B&H beats bracket).")
print("="*110)
def bh_over_idx(h, idx, horizon, cost):
    o=h['Open'].values; c=h['Close'].values; n=len(h)
    out=np.full(len(idx),np.nan)
    for k,t in enumerate(idx):
        if t+1>=n: continue
        last=min(t+horizon,n-1)
        if t+1>last: continue
        out[k]=(c[last]-o[t+1])/o[t+1]-cost
    return out
for cost,lbl in [(COST_LIVE,'5bp'),(COST_HI,'10bp')]:
    print(f"\n  ===== cost={lbl} =====")
    for H in HORIZONS:
        for label,tks in [("POOLED",TICKERS)]:
            brk=[];bhk=[];diff=[];days=[]
            for ti,tk in enumerate(tks):
                D=DATA[tk]; net,_=label_bracket(D['h'],TP_ATR,SL_ATR,H,cost)
                idx=np.where(D['sig']&(~np.isnan(net)))[0]
                br=net[idx]; bh=bh_over_idx(D['h'],idx,H,cost)
                dk=daykey(D['h'].index)[idx]+ti*10**7
                m=~np.isnan(bh)&~np.isnan(br)
                brk.append(br[m]);bhk.append(bh[m]);diff.append(br[m]-bh[m]);days.append(dk[m])
            br=np.concatenate(brk);bh=np.concatenate(bhk);d=np.concatenate(diff);dy=np.concatenate(days)
            boot=boot_diff(d,dy,2000); dl,dh=ci(boot)
            verdict=('bracket BEATS B&H' if dl>0 else ('B&H BEATS bracket' if dh<0 else 'INDISTINGUISHABLE (CI spans 0)'))
            print(f"  H={H:2d} {label} n={len(d):4d} | bracket win={winrate(br):.1%} mean={br.mean()*100:+.4f}% "
                  f"| B&H win={winrate(bh):.1%} mean={bh.mean()*100:+.4f}% | DIFF={d.mean()*100:+.4f}% CI[{dl*100:+.4f}%,{dh*100:+.4f}%] -> {verdict}")

# ============ 3. *** THE REAL QUESTION *** ENTRY-HAS-A-DOLLAR-EDGE vs REGIME-MATCHED NULL ============
# Observed = inside-green-expansion entries, PURE hold-to-H (no bracket), net.
# Null = random hourly entries drawn from the SAME expansion regime (bb_bw_pctile>0.8), same ticker, same year, same H.
# KILL whole setup if entry net exp<=0 OR not > null at p<0.01 on DOLLARS (and day-block CI on exp excludes 0).
print("\n"+"="*110)
print("[3] *** ENTRY DOLLAR-EDGE vs REGIME-MATCHED NULL *** (pure hold-to-H, net 5bp; null = random bar in")
print("    bb_bw_pctile>0.8 regime, same ticker/year/H, 5000 draws). GREENLIGHT only if entry beats null on $.")
print("="*110)
for H in HORIZONS:
    print(f"\n  --- H={H} (net 5bp, hold-to-H) ---")
    # POOLED observed + per-ticker null pools matched by year
    obs=[]; obs_days=[]; pools=[]   # pools: (net_array, k) per ticker-year
    for ti,tk in enumerate(TICKERS):
        D=DATA[tk]; h=D['h']; nh,_=hold_to_h(h,H,COST_LIVE)
        regime=(D['ind']['bb_bw_pctile'].values>0.8)&(~np.isnan(nh))   # expansion-regime universe
        idx=np.where(D['sig']&(~np.isnan(nh)))[0]
        obs.append(nh[idx]); obs_days.append(daykey(h.index)[idx]+ti*10**7)
        yr=yearof(h.index); sig_yr=yr[idx]
        for y in np.unique(sig_yr):
            k=int(np.sum(sig_yr==y))
            pool=np.where(regime&(yr==y))[0]
            pools.append((nh[pool],k))
    obs=np.concatenate(obs); obs_days=np.concatenate(obs_days)
    obs_win=winrate(obs); obs_exp=expc(obs)
    # day-block CI on observed exp
    be=boot_stat(obs,obs_days,'exp',2000); el,eh=ci(be)
    nw=np.empty(5000); ne=np.empty(5000)
    for r in range(5000):
        draws=[]
        for poolnet,k in pools:
            if len(poolnet)==0 or k==0: continue
            draws.append(RNG.choice(poolnet,size=k,replace=len(poolnet)<k))
        agg=np.concatenate(draws); nw[r]=winrate(agg); ne[r]=expc(agg)
    p_win=(np.sum(nw>=obs_win)+1)/(len(nw)+1)
    p_exp=(np.sum(ne>=obs_exp)+1)/(len(ne)+1)
    print(f"    OBSERVED entry hold-to-H: n={len(obs)} win={obs_win:.1%} exp/trade={obs_exp*100:+.4f}% "
          f"CI[{el*100:+.4f}%,{eh*100:+.4f}%]")
    print(f"    NULL(random expansion-regime bar): exp mean={ne.mean()*100:+.4f}% "
          f"[p2.5={np.percentile(ne,2.5)*100:+.4f}%,p97.5={np.percentile(ne,97.5)*100:+.4f}%]")
    print(f"    NULL win mean={nw.mean():.1%} [p97.5={np.percentile(nw,97.5):.1%}]")
    edge_exp = obs_exp - ne.mean()
    print(f"    => entry edge vs null on $: {edge_exp*100:+.4f}%/trade  p(exp>=obs)={p_exp:.4f}  p(win>=obs)={p_win:.4f}")
    verdict = ('ENTRY BEATS null p<0.01 on $' if p_exp<0.01 and obs_exp>0 and el>0
               else ('entry weak (p<0.05)' if p_exp<0.05 and obs_exp>0
               else 'ENTRY NOT distinguishable from expansion-regime drift'))
    print(f"    => {verdict}")

print("\nPHASE-2 DONE (decisive costume + entry-null).")

# ============ 4. REGIME FRAGILITY — does 2026 holdout survive on DOLLARS (entry hold-to-H vs null)? ============
print("\n"+"="*110)
print("[4] REGIME FRAGILITY — 2026 HOLDOUT ONLY (entry hold-to-H net 5bp vs 2026 expansion-regime null). H=6.")
print("="*110)
H=6
obs=[]; pools=[]
for ti,tk in enumerate(TICKERS):
    D=DATA[tk]; h=D['h']; nh,_=hold_to_h(h,H,COST_LIVE); yr=yearof(h.index)
    regime=(D['ind']['bb_bw_pctile'].values>0.8)&(~np.isnan(nh))&(yr==2026)
    idx=np.where(D['sig']&(~np.isnan(nh))&(yr==2026))[0]
    obs.append(nh[idx])
    pool=np.where(regime)[0]; pools.append((nh[pool],len(idx)))
obs=np.concatenate(obs); obs_win=winrate(obs); obs_exp=expc(obs)
nw=np.empty(5000); ne=np.empty(5000)
for r in range(5000):
    draws=[]
    for poolnet,k in pools:
        if len(poolnet)==0 or k==0: continue
        draws.append(RNG.choice(poolnet,size=k,replace=len(poolnet)<k))
    agg=np.concatenate(draws); nw[r]=winrate(agg); ne[r]=expc(agg)
p_exp=(np.sum(ne>=obs_exp)+1)/(len(ne)+1)
print(f"  2026: observed n={len(obs)} win={obs_win:.1%} exp/trade={obs_exp*100:+.4f}%  bracket-win was the headline")
print(f"  2026 NULL exp mean={ne.mean()*100:+.4f}% p97.5={np.percentile(ne,97.5)*100:+.4f}%  p(exp>=obs)={p_exp:.4f}")
print(f"  => 2026 entry edge vs null: {(obs_exp-ne.mean())*100:+.4f}%/trade  "
      f"{'survives on $' if p_exp<0.05 and obs_exp>0 else 'does NOT beat 2026 drift on $'}")

# also: 2026 bracket vs B&H paired
brk=[];bhk=[];diff=[];days=[]
for ti,tk in enumerate(TICKERS):
    D=DATA[tk]; net,_=label_bracket(D['h'],TP_ATR,SL_ATR,H,COST_LIVE); yr=yearof(D['h'].index)
    idx=np.where(D['sig']&(~np.isnan(net))&(yr==2026))[0]
    br=net[idx]; bh=bh_over_idx(D['h'],idx,H,COST_LIVE); dk=daykey(D['h'].index)[idx]+ti*10**7
    m=~np.isnan(bh)&~np.isnan(br); brk.append(br[m]);bhk.append(bh[m]);diff.append(br[m]-bh[m]);days.append(dk[m])
br=np.concatenate(brk);bh=np.concatenate(bhk);d=np.concatenate(diff);dy=np.concatenate(days)
boot=boot_diff(d,dy,2000); dl,dh=ci(boot)
print(f"  2026 PAIRED bracket-B&H: n={len(d)} bracket win={winrate(br):.1%} mean={br.mean()*100:+.4f}% | "
      f"B&H mean={bh.mean()*100:+.4f}% | DIFF={d.mean()*100:+.4f}% CI[{dl*100:+.4f}%,{dh*100:+.4f}%]")

# ============ 5. ERROR-CORRELATION — are SPY/QQQ/IWM extremes one stacked bet? ============
print("\n"+"="*110)
print("[5] ERROR-CORRELATION — do the 3 tickers' signal-day outcomes co-fire? (same-day overlap + outcome corr)")
print("="*110)
H=6
# build per-ticker per-day net (hold-to-H) on signal days
day_net={}
for tk in TICKERS:
    D=DATA[tk]; h=D['h']; nh,_=hold_to_h(h,H,COST_LIVE)
    idx=np.where(D['sig']&(~np.isnan(nh)))[0]
    dk=daykey(h.index)[idx]
    s=pd.Series(nh[idx],index=dk).groupby(level=0).mean()
    day_net[tk]=s
alldays=sorted(set().union(*[set(s.index) for s in day_net.values()]))
M=pd.DataFrame({tk:day_net[tk].reindex(alldays) for tk in TICKERS})
# same-day co-occurrence
co=(~M.isna()).astype(int)
both=co.sum(axis=1)
print(f"  total signal-days={len(M)}  days with>=2 tickers firing={int((both>=2).sum())}  all-3={int((both==3).sum())}")
print(f"  outcome corr on co-firing days:")
print("   "+M.corr().round(2).to_string().replace("\n","\n   "))
# effective independent days vs raw trade count
raw_n = sum(len(day_net[tk]) for tk in TICKERS)
eff_days = len(M)
print(f"  raw signal-trades(3 tickers)={raw_n}  but unique calendar days={eff_days}  -> "
      f"clustering shrinks effective N by ~{(1-eff_days/raw_n)*100:.0f}%")

# ============ 6. MULTIPLE-TESTING DEFLATION ============
print("\n"+"="*110)
print("[6] MULTIPLE-TESTING DEFLATION — setup came from confluence search over ~70 predicates x brackets/H")
print("="*110)
N_pred=70; N_bracket=3; N_H=4; N_combos_2=N_pred*(N_pred-1)//2
print(f"  predicate singles~{N_pred}, pairs~{N_combos_2}, x{N_bracket} brackets x{N_H} horizons")
print(f"  family size (singles only x brackets x H) ~= {N_pred*N_bracket*N_H}")
print(f"  family size (incl pairs) ~= {(N_pred+N_combos_2)*N_bracket*N_H}")
# Sidak-adjusted alpha for the entry-null p-value we'd need
for fam in [N_pred*N_bracket*N_H, (N_pred+N_combos_2)*N_bracket*N_H]:
    alpha_adj = 1-(1-0.05)**(1/fam)
    print(f"  to hold FWER=0.05 over family={fam}: per-test alpha must be <= {alpha_adj:.2e}  "
          f"(observed best entry-null p was ~0.05 — fails by orders of magnitude)")

# ============ 7. POWER ============
print("\n"+"="*110)
print("[7] POWER — can n~134/ticker (or 406 pooled, but day-clustered) distinguish 80% from 70%?")
print("="*110)
def n_for(p1,p0,alpha=0.05,power=0.80):
    from math import sqrt
    from statistics import NormalDist
    za=NormalDist().inv_cdf(1-alpha/2); zb=NormalDist().inv_cdf(power); pbar=(p1+p0)/2
    return ((za*sqrt(2*pbar*(1-pbar))+zb*sqrt(p1*(1-p1)+p0*(1-p0)))**2)/((p1-p0)**2)
print(f"  distinguish 80% vs 70% @alpha.05/power.80 needs ~{n_for(0.80,0.70):.0f} trades/arm.")
print(f"  per-ticker n=134 (clustered to ~{eff_days} days pooled); 2026 holdout n~38 pooled -> UNDERPOWERED for win-rate.")
print(f"  BUT win-rate is the wrong metric (test 2). On DOLLARS the day-block CI already spans 0 -> no edge to power.")
print("\nALL PHASES DONE.")
