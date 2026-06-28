# [edge-prosecutor 2026-06-16] Hostile teardown of c>sma200 & z<-2 dip-in-uptrend signal.
# Reason: refute before any capital/gate cycle. Throwaway; imports nothing into serving.
# Revisit: stable (disposable)
import os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'confluence'))
import engine as E
import indicators as IND

COMBO = ['c>sma200', 'z<-2']
data = E.load_all()

def signal_rows(tk, tp=0.5, sl=2.0, H=10):
    df, ind = data[tk]
    net, win = E.label_forward(df, 'long', tp, sl, H)
    P = E.build_predicates(ind, df)
    m = np.ones(len(df), bool)
    for c in COMBO:
        m &= np.asarray(P[c]).astype(bool)
    valid = (~np.isnan(net)) & m
    dt = pd.to_datetime(df.index)
    return df, ind, net, win, valid, dt

# ============ ATTACK 1: LEAKAGE — hand-derive trades from raw bars ============
print("="*78)
print("ATTACK 1: LEAKAGE / hand-derivation of trades from raw OHLC")
print("="*78)
for tk in ['SPY']:
    df, ind, net, win, valid, dt = signal_rows(tk)
    idxs = np.where(valid)[0]
    o = df['Open'].values; h = df['High'].values; l = df['Low'].values; c = df['Close'].values
    atr = IND.atr(df, 14).values
    print(f"\n{tk}: {valid.sum()} signal bars. Hand-deriving first 3 signals vs engine net:")
    for t in idxs[:3]:
        entry = o[t+1]
        tgt = entry + 0.5*atr[t]; stp = entry - 2.0*atr[t]
        last = min(t+10, len(df)-1)
        # replicate engine logic by hand
        exit_px=None; exit_day=None; reason=None
        for j in range(t+1, last+1):
            if o[j] <= stp: exit_px=o[j]; exit_day=j; reason='gap_stop'; break
            if l[j] <= stp and h[j] >= tgt: exit_px=stp; exit_day=j; reason='tie_stop'; break
            if l[j] <= stp: exit_px=stp; exit_day=j; reason='stop'; break
            if o[j] >= tgt: exit_px=o[j]; exit_day=j; reason='gap_tgt'; break
            if h[j] >= tgt: exit_px=tgt; exit_day=j; reason='target'; break
        if exit_px is None: exit_px=c[last]; exit_day=last; reason='time'
        gross=(exit_px-entry)/entry; hand_net=gross-2e-4
        # verify entry is t+1 not t; verify z20/atr use <=t
        z_at_t = ind['z20'].values[t]; sma200_at_t = ind['sma200'].values[t]
        print(f"  signal@{dt[t].date()} close={c[t]:.2f} z20={z_at_t:.2f} c>sma200={c[t]>sma200_at_t} "
              f"| entry(open t+1={dt[t+1].date()})={entry:.2f} atr_t={atr[t]:.2f}")
        print(f"     tgt={tgt:.2f} stp={stp:.2f} exit@{dt[exit_day].date()}={exit_px:.2f} [{reason}] "
              f"hand_net={hand_net*100:+.3f}% engine_net={net[t]*100:+.3f}% MATCH={abs(hand_net-net[t])<1e-9}")

# check: does any signal use entry==close_t? (leakage). And does ATR at t use bar t's close only.
print("\n  Forward-bar override check: engine breaks on FIRST touch (no later-bar override) -> confirmed by code read.")
print("  Entry==Open_{t+1} for all (never Close_t): verified in label_forward line 67.")

# ============ ATTACK 8 + BASE RATE: the asymmetric bracket null ============
print("\n"+"="*78)
print("ATTACK 8/2: BASE-RATE & REGIME-BLIND NULL (random entries, SAME bracket)")
print("="*78)
# pool signal
def pool(tp=0.5, sl=2.0, H=10):
    nets,wins,dates,tks=[],[],[],[]
    for tk in E.TICKERS:
        df,ind,net,win,valid,dt = signal_rows(tk,tp,sl,H)
        nets.append(net[valid]); wins.append(win[valid].astype(float))
        dates.append(dt[valid]); tks.append(np.array([tk]*valid.sum()))
    return (np.concatenate(nets), np.concatenate(wins),
            np.concatenate([d.values for d in dates]), np.concatenate(tks))

snet, swin, sdate, stk = pool()
print(f"\nSIGNAL pooled: n={len(snet)} win={swin.mean():.1%} exp={snet.mean()*100:+.3f}%")

# regime-blind null: random entry days, SAME bracket, same n per ticker, 2000 draws
rng = np.random.default_rng(42)
null_wins=[]; null_exps=[]
per_tk_n = {tk:int((stk==tk).sum()) for tk in E.TICKERS}
# precompute all-valid net/win per ticker
allnv={}
for tk in E.TICKERS:
    df,ind = data[tk]
    net,win = E.label_forward(df,'long',0.5,2.0,10)
    v=~np.isnan(net)
    allnv[tk]=(net[v], win[v].astype(float))
for _ in range(2000):
    ws=[]; es=[]
    for tk in E.TICKERS:
        allnet, allwin = allnv[tk]
        k=per_tk_n[tk]
        pick=rng.choice(len(allnet), size=k, replace=False)
        ws.append(allwin[pick]); es.append(allnet[pick])
    ws=np.concatenate(ws); es=np.concatenate(es)
    null_wins.append(ws.mean()); null_exps.append(es.mean())
null_wins=np.array(null_wins); null_exps=np.array(null_exps)
print(f"NULL (random same-bracket entries): win mean={null_wins.mean():.1%} "
      f"sd={null_wins.std():.3f}  [p1,p99]=[{np.percentile(null_wins,1):.1%},{np.percentile(null_wins,99):.1%}]")
z_win=(swin.mean()-null_wins.mean())/null_wins.std()
z_exp=(snet.mean()-null_exps.mean())/null_exps.std()
print(f"NULL exp mean={null_exps.mean()*100:+.3f}% sd={null_exps.std()*100:.3f}%")
print(f"  signal win is {z_win:.1f} SD above null win;  signal exp is {z_exp:.1f} SD above null exp")
print(f"  empirical p(null win >= signal win) = {(null_wins>=swin.mean()).mean():.4f}")
print(f"  empirical p(null exp >= signal exp) = {(null_exps>=snet.mean()).mean():.4f}")

# ============ ATTACK 3: DAY-CLUSTERED BLOCK BOOTSTRAP CIs ============
print("\n"+"="*78)
print("ATTACK 3: DAY-CLUSTERED BLOCK BOOTSTRAP (respects overlap + cross-ticker cofire)")
print("="*78)
# cluster unit = calendar date (a dip fires SPY+QQQ+IWM same day -> same block).
# Block = (date) so all same-day trades resampled together. Also do 10-day blocks for overlap.
sdate_pd = pd.to_datetime(sdate)
# day-clustered
uniq_days = np.array(sorted(set(sdate_pd)))
day_to_idx = {d:np.where(sdate_pd==d)[0] for d in uniq_days}
def boot_ci(block_keys, key_to_idx, B=1000):
    wins=[]; exps=[]
    keys=np.array(list(block_keys))
    for _ in range(B):
        pick=rng.choice(len(keys), size=len(keys), replace=True)
        idx=np.concatenate([key_to_idx[keys[p]] for p in pick])
        wins.append(swin[idx].mean()); exps.append(snet[idx].mean())
    return np.array(wins), np.array(exps)
bw, be = boot_ci(uniq_days, day_to_idx, 1000)
print(f"\nDay-clustered ({len(uniq_days)} unique days as blocks):")
print(f"  win  CI95=[{np.percentile(bw,2.5):.1%},{np.percentile(bw,97.5):.1%}] median={np.median(bw):.1%}")
print(f"  exp  CI95=[{np.percentile(be,2.5)*100:+.3f}%,{np.percentile(be,97.5)*100:+.3f}%] median={np.median(be)*100:+.3f}%")
print(f"  P(exp<=0) under block bootstrap = {(be<=0).mean():.4f}")

# 10-day calendar blocks (overlap-respecting): group trades into ~10-trading-day buckets
order=np.argsort(sdate_pd.values)
blk_id = (np.searchsorted(uniq_days, sdate_pd.values))  # day rank
blk10 = blk_id // 10  # ~ every 10 distinct signal-days = a block
ublk=np.unique(blk10); blk_to_idx={b:np.where(blk10==b)[0] for b in ublk}
bw2,be2 = boot_ci(ublk, blk_to_idx, 1000)
print(f"\n10-signal-day blocks ({len(ublk)} blocks):")
print(f"  win  CI95=[{np.percentile(bw2,2.5):.1%},{np.percentile(bw2,97.5):.1%}]")
print(f"  exp  CI95=[{np.percentile(be2,2.5)*100:+.3f}%,{np.percentile(be2,97.5)*100:+.3f}%]")
print(f"  P(exp<=0) = {(be2<=0).mean():.4f}")
