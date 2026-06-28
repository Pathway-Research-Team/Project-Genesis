# [edge-prosecutor 2026-06-17] DECISIVE adjudication: DAILY dip-in-uptrend LONG real dollar edge vs B&H drift?
# Reason: SAME methodology as intraday harness — purged/embargoed WF + day-clustered block bootstrap CIs
#         + PAIRED bracket-minus-B&H (the test never run on this signal) + drift-respecting-exit controls
#         + random-drop entry-timing null + power. Costs at 2bp(backtest) AND 5bp(live).
# Revisit: throwaway; re-run if cache refreshed. Reads daily parquet directly (offline, fresh thru 2026-06-16).
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import indicators as IND

CACHE = os.path.join(HERE, 'confluence', '.cache')
COST_BT   = 2e-4   # engine.py:23 backtest 2bp round trip
COST_LIVE = 5e-4   # live 5bp round trip
H = 10             # 10 trading-day horizon (matches the validated claim)
TP_ATR, SL_ATR = 0.5, 2.0   # the OLD bracket under test
RNG = np.random.default_rng(20260617)

# ---------------- DATA: daily bars, trim QQQ's 2005-2010 hole like engine._trim_to_contiguous ----------------
def trim_contiguous(df, max_gap_days=40):
    dt = pd.to_datetime(df.index)
    gaps = dt.to_series().diff().dt.days
    big = gaps[gaps > max_gap_days]
    if len(big):
        df = df[df.index >= big.index[-1]]
    return df

def load_daily(tk):
    p = f"{CACHE}/daily_{tk}_2004-01-01_2026-06-16.parquet"
    df = pd.read_parquet(p)[['Open','High','Low','Close','Volume']].sort_index()
    df = df[~df.index.duplicated(keep='first')]
    return trim_contiguous(df)

# ---------------- TOUCH-LABEL bracket (mirrors engine.label_forward exactly) -> net@cost, exit index ----------------
def label_bracket(df, tp_atr, sl_atr, horizon, cost):
    o=df['Open'].values; h=df['High'].values; l=df['Low'].values; c=df['Close'].values
    atr=IND.atr(df,14).values; n=len(df)
    net=np.full(n,np.nan); exit_t=np.full(n,-1,dtype=int)
    for t in range(n):
        if t+1>=n or np.isnan(atr[t]): continue
        last=min(t+horizon,n-1)
        if t+1>last: continue
        entry=o[t+1]; tgt=entry+tp_atr*atr[t]; stp=entry-sl_atr*atr[t]
        exit_px=None; ej=last
        for j in range(t+1,last+1):
            if o[j]<=stp: exit_px=o[j]; ej=j; break          # gap-through stop
            if l[j]<=stp and h[j]>=tgt: exit_px=stp; ej=j; break  # tie -> stop
            if l[j]<=stp: exit_px=stp; ej=j; break
            if o[j]>=tgt: exit_px=o[j]; ej=j; break           # gap-through target
            if h[j]>=tgt: exit_px=tgt; ej=j; break
        if exit_px is None: exit_px=c[last]; ej=last
        net[t]=(exit_px-entry)/entry - cost
        exit_t[t]=ej
    return net, exit_t

# pure hold-to-horizon (no bracket): buy Open[t+1], exit Close[t+H], net of cost. Returns net + exit idx.
def hold_to_h(df, horizon, cost):
    o=df['Open'].values; c=df['Close'].values; n=len(df)
    net=np.full(n,np.nan); exit_t=np.full(n,-1,dtype=int)
    for t in range(n):
        if t+1>=n: continue
        last=min(t+horizon,n-1)
        if t+1>last: continue
        net[t]=(c[last]-o[t+1])/o[t+1] - cost
        exit_t[t]=last
    return net, exit_t

def winrate(x): return float(np.mean(np.asarray(x)>0)) if len(x) else np.nan
def expc(x): return float(np.mean(x)) if len(x) else np.nan

# day-clustered block bootstrap: resample ENTRY DATES with replacement
def block_boot(net, days, stat='win', reps=2000):
    uniq=np.unique(days); by={d:net[days==d] for d in uniq}
    out=np.empty(reps)
    for r in range(reps):
        pick=RNG.choice(uniq,size=len(uniq),replace=True)
        agg=np.concatenate([by[d] for d in pick])
        out[r]=winrate(agg) if stat=='win' else expc(agg)
    return out

def ci(b,lo=2.5,hi=97.5): return np.nanpercentile(b,lo), np.nanpercentile(b,hi)

def daykey(df): return pd.to_datetime(df.index).normalize().values.astype('datetime64[D]').astype(np.int64)
def yearof(df): return pd.to_datetime(df.index).year.values

print("="*108)
print("DECISIVE ADJUDICATION — DAILY dip-in-uptrend LONG  (Close>SMA200 & z20<-2)  bracket tp%.1f/sl%.1f/H%d"%(TP_ATR,SL_ATR,H))
print("="*108)

DATA={}
for tk in ['SPY','QQQ','IWM']:
    df=load_daily(tk); ind=IND.compute(df)
    net_bt, exit_t = label_bracket(df, TP_ATR, SL_ATR, H, COST_BT)
    net_lv = net_bt - (COST_LIVE-COST_BT)         # net @ 5bp
    valid=~np.isnan(net_bt)
    sig=(df['Close'].values>ind['sma200'].values)&(ind['z20'].values< -2)
    DATA[tk]=dict(df=df,ind=ind,net_bt=net_bt,net_lv=net_lv,exit_t=exit_t,valid=valid,sig=sig)
    print(f"  {tk}: {len(df)} daily bars {pd.Timestamp(df.index.min()).date()}..{pd.Timestamp(df.index.max()).date()}  signal-armed&valid={int((sig&valid).sum())}")

# ====================== 1. REPRODUCE HEADLINE (sanity, full sample, costs 2bp) ======================
print("\n"+"="*108)
print("[1] REPRODUCE HEADLINE (full sample, bracket tp0.5/sl2.0/H10, cost 2bp) — confirm SPY~88%, pooled~88%")
print("="*108)
def pf(net):
    g=net[net>0].sum(); ll=-net[net<0].sum()
    return g/ll if ll>0 else float('inf')
pooled_full=[]
for tk in ['SPY','QQQ','IWM']:
    D=DATA[tk]; m=D['sig']&D['valid']; nt=D['net_bt'][m]
    pooled_full.append(nt)
    print(f"  {tk}: n={len(nt):4d}  win={winrate(nt):.1%}  exp={expc(nt)*100:+.3f}%  PF={pf(nt):.2f}")
pf_all=np.concatenate(pooled_full)
print(f"  POOLED: n={len(pf_all):4d}  win={winrate(pf_all):.1%}  exp={expc(pf_all)*100:+.3f}%  PF={pf(pf_all):.2f}")

# ====================== 2. PURGED + EMBARGOED WALK-FORWARD ======================
# Rule is FIXED (no fit) so OOS pooled == full sample MINUS purged boundary trades.
# Folds by year blocks. Embargo>=H: purge any entry whose touch-exit crosses the fold's last bar.
print("\n"+"="*108)
print("[2] PURGED + EMBARGOED WALK-FORWARD (net @ 5bp). Embargo>=H=%d days; purge entries whose [entry,exit] crosses fold boundary."%H)
print("="*108)
FOLDS=[(2004,2010),(2011,2016),(2017,2020),(2021,2023),(2024,2026)]
def kept_idx(tk, sig_override=None):
    D=DATA[tk]; df=D['df']; yr=yearof(df); n=len(df)
    sigv=(D['sig'] if sig_override is None else sig_override)&D['valid']
    keep=[]
    for (y0,y1) in FOLDS:
        test=(yr>=y0)&(yr<=y1); ti=np.where(test)[0]
        if len(ti)==0: continue
        b=ti.max()
        idx=np.where(sigv&test)[0]
        keep+=[t for t in idx if D['exit_t'][t]<=b]   # purge boundary crossers
    return np.array(sorted(keep),dtype=int)

pooled_net={}; pooled_day={}
for tk in ['SPY','QQQ','IWM']:
    D=DATA[tk]; df=D['df']; yr=yearof(df); dk=daykey(df)
    print(f"\n  --- {tk} ---")
    ki=kept_idx(tk)
    for (y0,y1) in FOLDS:
        test=(yr>=y0)&(yr<=y1)
        fk=[t for t in ki if test[t]]
        nt=D['net_lv'][fk]
        if len(fk):
            print(f"    fold {y0}-{y1}: n={len(fk):3d}  win={winrate(nt):.1%}  exp={expc(nt)*100:+.3f}%")
        else:
            print(f"    fold {y0}-{y1}: n=0")
    nt=D['net_lv'][ki]
    pooled_net[tk]=nt; pooled_day[tk]=dk[ki]
    print(f"    POOLED OOS(purged) {tk}: n={len(nt)}  win={winrate(nt):.1%}  exp={expc(nt)*100:+.3f}%  PF={pf(nt):.2f}")

allnet=np.concatenate([pooled_net[t] for t in ['SPY','QQQ','IWM']])
allday=np.concatenate([pooled_day['SPY'], pooled_day['QQQ']+10**7, pooled_day['IWM']+2*10**7])
print(f"\n  POOLED OOS(purged) ALL: n={len(allnet)}  win={winrate(allnet):.1%}  exp={expc(allnet)*100:+.3f}%  PF={pf(allnet):.2f}")

# ====================== 2b. block-bootstrap CIs on the purged OOS net ======================
print("\n"+"="*108)
print("[2b] DAY-CLUSTERED BLOCK BOOTSTRAP 95%% CIs on purged OOS (2000 reps, cluster by entry DATE)")
print("="*108)
def report_ci(label,net,days):
    bw=block_boot(net,days,'win',2000); be=block_boot(net,days,'exp',2000)
    wl,wh=ci(bw); el,eh=ci(be)
    print(f"  {label:14s} n={len(net):4d}  WIN={winrate(net):.1%} CI[{wl:.1%},{wh:.1%}]   EXP/trade={expc(net)*100:+.3f}% CI[{el*100:+.3f}%,{eh*100:+.3f}%]")
    return (winrate(net),wl,wh,expc(net),el,eh)
res_spy=report_ci("SPY (2bp->5bp)",pooled_net['SPY'],pooled_day['SPY'])
res_all=report_ci("POOLED(3)",allnet,allday)

# also at 2bp for the win-rate (what the claim used)
for tk in ['SPY','POOLED']:
    if tk=='SPY':
        ki=kept_idx('SPY'); nt=DATA['SPY']['net_bt'][ki]; dd=daykey(DATA['SPY']['df'])[ki]
    else:
        nts=[];dds=[]
        for ti,t in enumerate(['SPY','QQQ','IWM']):
            ki=kept_idx(t); nts.append(DATA[t]['net_bt'][ki]); dds.append(daykey(DATA[t]['df'])[ki]+ti*10**7)
        nt=np.concatenate(nts); dd=np.concatenate(dds)
    bw=block_boot(nt,dd,'win',2000); wl,wh=ci(bw)
    print(f"  [2bp] {tk:7s} win={winrate(nt):.1%} CI[{wl:.1%},{wh:.1%}] exp={expc(nt)*100:+.3f}%")

# ====================== 3. THE DECISIVE TEST: PAIRED bracket - B&H, net of SAME cost ======================
# B&H: buy Open[t+1], hold exactly H days, exit Close[t+H], net of SAME cost. Paired over identical kept entries.
print("\n"+"="*108)
print("[3] *** DECISIVE *** PAIRED  bracket_net - B&H_net  over IDENTICAL kept entries (B&H net of SAME cost).")
print("    Day-block bootstrap (2000 reps) of mean paired diff. CI must EXCLUDE 0 for the bracket to add value.")
print("="*108)
def bh_net(df, idx, horizon, cost):
    o=df['Open'].values; c=df['Close'].values; n=len(df)
    out=np.full(len(idx),np.nan)
    for k,t in enumerate(idx):
        if t+1>=n: continue
        last=min(t+horizon,n-1)
        if t+1>last: continue
        out[k]=(c[last]-o[t+1])/o[t+1] - cost
    return out
for cost,lbl in [(COST_BT,'2bp'),(COST_LIVE,'5bp')]:
    print(f"\n  --- cost={lbl} ---")
    for label,tks in [("SPY",['SPY']),("POOLED",['SPY','QQQ','IWM'])]:
        brk=[];bhk=[];diff=[];days=[]
        for ti,tk in enumerate(tks):
            D=DATA[tk]; df=D['df']; ki=kept_idx(tk)
            br=D['net_bt'][ki]-(cost-COST_BT)          # bracket net @ this cost
            bh=bh_net(df,ki,H,cost)                     # B&H net @ same cost
            dk=daykey(df)[ki]+ti*10**7
            m=~np.isnan(bh)
            brk.append(br[m]);bhk.append(bh[m]);diff.append(br[m]-bh[m]);days.append(dk[m])
        br=np.concatenate(brk);bh=np.concatenate(bhk);d=np.concatenate(diff);dy=np.concatenate(days)
        uniq=np.unique(dy);by={x:d[dy==x] for x in uniq}
        boot=np.array([np.mean(np.concatenate([by[x] for x in RNG.choice(uniq,len(uniq),True)])) for _ in range(2000)])
        dl,dh=ci(boot)
        verdict=('bracket BEATS B&H' if dl>0 else ('B&H BEATS bracket' if dh<0 else 'INDISTINGUISHABLE (CI spans 0)'))
        print(f"  {label:7s} n={len(d):4d}  bracket: win={winrate(br):.1%} mean={br.mean()*100:+.3f}% | "
              f"B&H: win={winrate(bh):.1%} mean={bh.mean()*100:+.3f}%")
        print(f"          DIFF(bracket-B&H) mean={d.mean()*100:+.4f}%  CI[{dl*100:+.4f}%,{dh*100:+.4f}%]  -> {verdict}")

# ====================== 4a. CONTROL: hold-to-horizon vs B&H over kept entries (sanity, should be ~identical) ======================
print("\n"+"="*108)
print("[4a] CONTROL (sanity): hold-to-horizon(net) vs B&H(net) over kept entries — should be ~identical (both = drift over window).")
print("="*108)
for label,tks in [("SPY",['SPY']),("POOLED",['SPY','QQQ','IWM'])]:
    h2h=[];bhk=[]
    for tk in tks:
        D=DATA[tk]; df=D['df']; ki=kept_idx(tk)
        nh,_=hold_to_h(df,H,COST_LIVE)
        h2h.append(nh[ki]); bhk.append(bh_net(df,ki,H,COST_LIVE))
    h2h=np.concatenate(h2h);bhk=np.concatenate(bhk)
    m=~np.isnan(h2h)&~np.isnan(bhk)
    print(f"  {label:7s} hold-to-H win={winrate(h2h[m]):.1%} mean={h2h[m].mean()*100:+.3f}%  | B&H win={winrate(bhk[m]):.1%} mean={bhk[m].mean()*100:+.3f}%  (max|diff|={np.max(np.abs(h2h[m]-bhk[m]))*1e6:.2f}e-6)")

# ====================== 4b. CONTROL: DRIFT-RESPECTING exits — does ANY exit beat B&H net? ======================
print("\n"+"="*108)
print("[4b] DRIFT-RESPECTING EXITS over kept entries vs B&H(net 5bp). PAIRED diff CI (day-block, 2000 reps).")
print("     If the 0.5/2.0 bracket fails, does a wider-target / pure-hold / trailing exit beat B&H?")
print("="*108)
def trailing_net(df, idx, horizon, atr_mult, cost):
    # chandelier trailing stop: stop = (running max High since entry) - atr_mult*ATR_entry; exit at Close[t+H] else stop
    o=df['Open'].values;h=df['High'].values;l=df['Low'].values;c=df['Close'].values
    atr=IND.atr(df,14).values; n=len(df); out=np.full(len(idx),np.nan)
    for k,t in enumerate(idx):
        if t+1>=n or np.isnan(atr[t]): continue
        last=min(t+horizon,n-1)
        if t+1>last: continue
        entry=o[t+1]; peak=h[t+1]; xp=None
        for j in range(t+1,last+1):
            peak=max(peak,h[j]); stp=peak-atr_mult*atr[t]
            if o[j]<=stp: xp=o[j]; break
            if l[j]<=stp: xp=stp; break
        if xp is None: xp=c[last]
        out[k]=(xp-entry)/entry - cost
    return out
exits=[("0.5/2.0 bracket (OLD)", lambda df,ki: DATA_tk_net(df,ki,0.5,2.0)),
       ("1.5/2.0 bracket",       lambda df,ki: DATA_tk_net(df,ki,1.5,2.0)),
       ("3.0/3.0 bracket",       lambda df,ki: DATA_tk_net(df,ki,3.0,3.0)),
       ("pure hold-to-H",        lambda df,ki: hold_to_h(df,H,COST_LIVE)[0][ki]),
       ("trailing 2.0ATR",       lambda df,ki: trailing_net(df,ki,H,2.0,COST_LIVE)),
       ("trailing 3.0ATR",       lambda df,ki: trailing_net(df,ki,H,3.0,COST_LIVE))]
def DATA_tk_net(df,ki,tp,sl):
    nb,_=label_bracket(df,tp,sl,H,COST_LIVE); return nb[ki]
for label,tks in [("SPY",['SPY']),("POOLED",['SPY','QQQ','IWM'])]:
    print(f"\n  --- {label} (net 5bp) ---")
    for nm,fn in exits:
        ex=[];bhk=[];diff=[];days=[]
        for ti,tk in enumerate(tks):
            D=DATA[tk]; df=D['df']; ki=kept_idx(tk)
            e=fn(df,ki); bh=bh_net(df,ki,H,COST_LIVE); dk=daykey(df)[ki]+ti*10**7
            m=~np.isnan(e)&~np.isnan(bh)
            ex.append(e[m]);bhk.append(bh[m]);diff.append(e[m]-bh[m]);days.append(dk[m])
        e=np.concatenate(ex);bh=np.concatenate(bhk);d=np.concatenate(diff);dy=np.concatenate(days)
        uniq=np.unique(dy);by={x:d[dy==x] for x in uniq}
        boot=np.array([np.mean(np.concatenate([by[x] for x in RNG.choice(uniq,len(uniq),True)])) for _ in range(2000)])
        dl,dh=ci(boot)
        v=('BEATS B&H' if dl>0 else ('LOSES to B&H' if dh<0 else 'ties B&H (CI~0)'))
        print(f"    {nm:22s} win={winrate(e):.1%} mean={e.mean()*100:+.3f}%  diff-vs-B&H={d.mean()*100:+.4f}% CI[{dl*100:+.4f}%,{dh*100:+.4f}%] -> {v}")

# ====================== 4c. CONTROL: random-drop / all-eligible-uptrend-day null on ENTRY TIMING ======================
# Is buying THIS dip better than buying a RANDOM uptrend day (Close>SMA200) with the SAME hold-to-H, net?
# This isolates ENTRY TIMING from drift+bracket. Match by year so regime mix is comparable.
print("\n"+"="*108)
print("[4c] RANDOM-DROP NULL on ENTRY TIMING (net 5bp, hold-to-H to isolate timing from bracket geometry).")
print("     Observed = dip entries (hold-to-H net). Null = same #entries/year drawn from all uptrend days that year. 5000 draws.")
print("="*108)
for label,tks in [("SPY",['SPY']),("POOLED",['SPY','QQQ','IWM'])]:
    obs=[]; pools=[]   # pools: list of (net_array_for_year, k)
    for tk in tks:
        D=DATA[tk]; df=D['df']; yr=yearof(df); v=D['valid']
        nh,exh=hold_to_h(df,H,COST_LIVE)
        uptrend=(df['Close'].values>D['ind']['sma200'].values)&v&(~np.isnan(nh))
        ki=kept_idx(tk)                         # dip entries (purged)
        obs.append(nh[ki])
        dip_yr=yr[ki]
        for y in np.unique(dip_yr):
            k=int(np.sum(dip_yr==y))
            pool=np.where(uptrend&(yr==y))[0]
            pools.append((nh[pool], k))
    obs=np.concatenate(obs); obs_win=winrate(obs); obs_exp=expc(obs)
    nw=np.empty(5000); ne=np.empty(5000)
    for r in range(5000):
        draws=[]
        for poolnet,k in pools:
            if len(poolnet)==0 or k==0: continue
            draws.append(RNG.choice(poolnet,size=k,replace=len(poolnet)<k))
        agg=np.concatenate(draws); nw[r]=winrate(agg); ne[r]=expc(agg)
    p_win=(np.sum(nw>=obs_win)+1)/(len(nw)+1)
    p_exp=(np.sum(ne>=obs_exp)+1)/(len(ne)+1)
    print(f"  --- {label} --- observed dip (hold-to-H net5): win={obs_win:.1%} exp={obs_exp*100:+.3f}%  n={len(obs)}")
    print(f"    NULL(random uptrend day) win mean={nw.mean():.1%} [p2.5={np.percentile(nw,2.5):.1%},p97.5={np.percentile(nw,97.5):.1%}]  p(win>=obs)={p_win:.4f}")
    print(f"    NULL exp mean={ne.mean()*100:+.3f}% [p97.5={np.percentile(ne,97.5)*100:+.3f}%]  p(exp>=obs)={p_exp:.4f}")
    print(f"    => entry-timing {'BEATS random uptrend day (p<0.05)' if p_win<0.05 or p_exp<0.05 else 'NOT distinguishable from random uptrend day (p>=0.05)'}")

# ====================== 5. POWER ======================
print("\n"+"="*108)
print("[5] POWER — can n distinguish 80% from 70%? (and bracket from drift?)")
print("="*108)
def n_for(p1,p0,alpha=0.05,power=0.80):
    from math import sqrt
    from statistics import NormalDist
    za=NormalDist().inv_cdf(1-alpha/2); zb=NormalDist().inv_cdf(power); pbar=(p1+p0)/2
    return ((za*sqrt(2*pbar*(1-pbar))+zb*sqrt(p1*(1-p1)+p0*(1-p0)))**2)/((p1-p0)**2)
print(f"  Two-proportion: distinguish 80%% vs 70%% @alpha.05/power.80 needs ~{n_for(0.80,0.70):.0f} trades/arm.")
print(f"  SPY OOS-purged n={len(pooled_net['SPY'])}; POOLED n={len(allnet)}.")
hw_spy=(res_spy[2]-res_spy[1])/2; hw_all=(res_all[2]-res_all[1])/2
print(f"  SPY win-CI half-width (day-clustered) = +/-{hw_spy:.1%} -> MDE(win)~{2*hw_spy:.1%}")
print(f"  POOLED win-CI half-width = +/-{hw_all:.1%} -> MDE(win)~{2*hw_all:.1%}")
print("\n"+"="*108); print("DONE."); print("="*108)
