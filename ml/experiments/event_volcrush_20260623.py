# [options-economist 2026-06-23] MEASURE Candidate #2 (FOMC event vol-crush sell) wedge vs edge on real SPY chains.
# Reason: before any adopt, quantify the 4-leg iron-fly round-trip cost in $ and vol pts and the implied-vs-realized
#         event move + loss-tail frequency. Correct settlement formula (NO per-leg clip; the 0DTE bug).
# Revisit: stable as a one-shot measurement; re-run if SPXW/XSP near-dated chains get backfilled for event dates.
"""
Candidate #2 — Scheduled-event vol-crush sell, MEASURED on real cached SPY chains (2022-2026).

STRUCTURE: at the pre-FOMC close (T-1), sell an ATM iron-fly on the SPY expiry that covers the event:
  - FOMC decision 2:00pm ET -> the SAME-event-day 0DTE captures the crush cleanly, BUT we enter T-1 close,
    so the contract held is the expiry = event day (1 DTE at entry) where available, else next available.
  - short ATM straddle (sell ATM call + ATM put) + long wings (buy call K+W, buy put K-W) = iron-fly, W=$5.
SETTLEMENT (post-event EOD, intrinsic at the underlying close on expiry): CORRECT, no per-leg clip:
    fly_owed = min( |S_settle - K| , W )       # iron-fly max loss is W beyond the wing
    pnl = net_credit - fly_owed - fees
COST WEDGE: sell shorts @ bid, buy longs @ ask (conservative crossing-the-spread). Fee $0.01/sh/contract leg.
LEAK CHECK: entry uses ONLY the T-1 close chain; settle uses ONLY the expiry-day underlying close.
            FOMC date is known weeks ahead -> timing is legal. No realized move used to pick entry.
"""
import os, sys, glob, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(HERE, '.cache')
RNG = np.random.default_rng(7); W = 5.0; FEE = 0.01  # $/share per leg

FOMC = ["2022-01-26","2022-03-16","2022-05-04","2022-06-15","2022-07-27","2022-09-21","2022-11-02","2022-12-14",
        "2023-02-01","2023-03-22","2023-05-03","2023-06-14","2023-07-26","2023-09-20","2023-11-01","2023-12-13",
        "2024-01-31","2024-03-20","2024-05-01","2024-06-12","2024-07-31","2024-09-18","2024-11-07","2024-12-18",
        "2025-01-29","2025-03-19","2025-05-07","2025-06-18","2025-07-30","2025-09-17","2025-10-29","2025-12-10",
        "2026-01-28","2026-03-18","2026-04-29"]

def yyyymmdd(d): return int(d.strftime('%Y%m%d'))
def to_date(i):
    s=str(i); return dt.date(int(s[:4]),int(s[4:6]),int(s[6:8]))

# trading calendar from cached SPY chain dates (those are the only days we can price)
CHAIN_DAYS = sorted(int(os.path.basename(f).split('_')[2].split('.')[0]) for f in glob.glob(f'{C}/optchain_SPY_*.parquet'))
CHAIN_SET = set(CHAIN_DAYS)

def prev_chain_day(event_i):
    prior=[d for d in CHAIN_DAYS if d < event_i]
    return prior[-1] if prior else None

def load(day):
    f=f'{C}/optchain_SPY_{day}.parquet'
    return pd.read_parquet(f) if os.path.exists(f) else None

def settle_close(expiry_i):
    """underlying close on the expiry day, from that day's chain (Theta underlying_price)."""
    ch=load(expiry_i)
    if ch is None or len(ch)==0: return None
    return float(ch['underlying_price'].median())

rows=[]
for ev in FOMC:
    edate=dt.date.fromisoformat(ev); ei=yyyymmdd(edate)
    entry_i = prev_chain_day(ei)
    if entry_i is None: continue
    ch = load(entry_i)
    if ch is None or len(ch)==0: continue
    spot = float(ch['underlying_price'].median())
    # pick the expiry that COVERS the event: smallest exp >= event date (so the event move is inside the contract)
    exps = sorted(ch.exp.unique())
    cover = [e for e in exps if e >= ei]
    if not cover: continue
    exp = cover[0]
    dte_entry = (to_date(exp) - to_date(entry_i)).days
    if dte_entry > 5: continue  # only near-dated; want the event premium, not a monthly
    sub = ch[ch.exp==exp]
    calls = sub[sub.right=='C'].copy(); puts = sub[sub.right=='P'].copy()
    if calls.empty or puts.empty: continue
    # ATM strike = nearest listed strike to spot present in BOTH rights
    common = sorted(set(calls.strike) & set(puts.strike))
    if not common: continue
    K = min(common, key=lambda k: abs(k-spot))
    cK_b = float(calls.loc[calls.strike==K,'bid'].iloc[0]); cK_a=float(calls.loc[calls.strike==K,'ask'].iloc[0])
    pK_b = float(puts.loc[puts.strike==K,'bid'].iloc[0]);  pK_a=float(puts.loc[puts.strike==K,'ask'].iloc[0])
    # wings
    cw = [k for k in calls.strike if k>=K+W]; pw=[k for k in puts.strike if k<=K-W]
    if not cw or not pw: continue
    cWk = min(cw); pWk=max(pw)
    cW_a = float(calls.loc[calls.strike==cWk,'ask'].iloc[0]); pW_a=float(puts.loc[puts.strike==pWk,'ask'].iloc[0])
    cW_b = float(calls.loc[calls.strike==cWk,'bid'].iloc[0]); pW_b=float(puts.loc[puts.strike==pWk,'bid'].iloc[0])
    if min(cK_b,pK_b)<=0 or cK_a<=0 or pK_a<=0: continue
    # mid prices (for measuring the "true" credit and wedge separately)
    cK_m=(cK_b+cK_a)/2; pK_m=(pK_b+pK_a)/2; cW_m=(cW_b+cW_a)/2; pW_m=(pW_b+pW_a)/2
    mid_credit = (cK_m+pK_m) - (cW_m+pW_m)      # what you'd get at mids (no wedge)
    fill_credit = (cK_b+pK_b) - (cW_a+pW_a)     # conservative cross-spread credit you actually collect
    wedge_entry = mid_credit - fill_credit       # $/sh lost crossing the 4-leg spread at ENTRY only
    # implied event move (straddle price as % of spot) and ATM IV
    straddle = cK_m + pK_m
    atm_iv = float(np.nanmedian([calls.loc[calls.strike==K,'iv'].iloc[0], puts.loc[puts.strike==K,'iv'].iloc[0]]))
    # settle
    S = settle_close(exp)
    if S is None: continue
    realized_move = abs(S - spot)
    # CORRECT iron-fly payoff at expiry (no per-leg clip)
    fly_owed = min(abs(S - K), W)
    net_held_to_settle = fill_credit - fly_owed - 4*FEE   # held to expiry (exit = intrinsic), 4 legs of fee
    rows.append(dict(ev=ev, yr=int(ev[:4]), entry=entry_i, exp=exp, dte=dte_entry, spot=spot, K=K, S=S,
                     straddle=straddle, impl_move_pct=100*straddle/spot, real_move=realized_move,
                     real_move_pct=100*realized_move/spot, atm_iv=atm_iv,
                     mid_credit=mid_credit, fill_credit=fill_credit, wedge_entry=wedge_entry,
                     wedge_pct_of_credit=100*wedge_entry/mid_credit if mid_credit>0 else np.nan,
                     fly_owed=fly_owed, net=net_held_to_settle,
                     breach=1 if abs(S-K)>=W else 0))

df=pd.DataFrame(rows)
if len(df)==0:
    print("NO event rows priced"); sys.exit()

def block_ci(x, key, n=4000):
    uniq=np.unique(key); by={k:x[key==k] for k in uniq}
    bs=[np.concatenate([by[k] for k in RNG.choice(uniq,len(uniq))]).mean() for _ in range(n)]
    return np.percentile(bs,2.5), np.percentile(bs,97.5)

print(f"\n=== CANDIDATE #2: SPY FOMC iron-fly (ATM, ${W:.0f} wings), MEASURED on real chains ===")
print(f"events priced: {len(df)} / {len(FOMC)}   entry=T-1 close, settle=expiry close (CORRECT payoff)\n")
print(f"IMPLIED event move (straddle): mean {df.impl_move_pct.mean():.2f}% of spot   ATM IV mean {df.atm_iv.mean():.3f}")
print(f"REALIZED event move:           mean {df.real_move_pct.mean():.2f}% of spot")
print(f"  over-pricing (impl-real):    mean {df.impl_move_pct.mean()-df.real_move_pct.mean():+.2f}%   (positive=seller edge before cost)")
print(f"  per-event impl>real share:   {(df.impl_move_pct>df.real_move_pct).mean():.0%}\n")
print(f"COST WEDGE (4-leg, ENTRY cross-spread only): mean ${df.wedge_entry.mean():.3f}/sh = {df.wedge_pct_of_credit.mean():.0f}% of mid-credit")
print(f"  mean mid-credit ${df.mid_credit.mean():.3f}/sh   mean fill-credit ${df.fill_credit.mean():.3f}/sh")
print(f"  (held-to-expiry exit = intrinsic, so the SETTLE side pays NO extra spread; round-trip wedge ~= entry wedge)\n")
lo,hi=block_ci(df.net.values, df.yr.values)
print(f"NET P&L held-to-settle (correct payoff, conservative fills, ${FEE}/leg):")
print(f"  mean {df.net.mean():+.3f}/sh  block-CI[{lo:+.3f},{hi:+.3f}]  win {(df.net>0).mean():.0%}  median {np.median(df.net):+.3f}")
print(f"  worst {df.net.min():+.3f}  breach rate (|move|>=wing) {df.breach.mean():.0%}  max risk/sh {W-df.fill_credit.mean():.2f}")
print(f"  drop-top-3 mean {np.sort(df.net.values)[:-3].mean():+.3f}")
print("\n  by year:")
for y in sorted(df.yr.unique()):
    s=df[df.yr==y]
    print(f"    {y}: net {s.net.mean():+.3f}  win {(s.net>0).mean():.0%}  impl {s.impl_move_pct.mean():.2f}% real {s.real_move_pct.mean():.2f}%  n{len(s)}")
print("\n  per-event detail (worst 6 by net):")
for _,r in df.sort_values('net').head(6).iterrows():
    print(f"    {r.ev} dte{r.dte} K{r.K:.0f} spot{r.spot:.1f} S{r.S:.1f} move{r.real_move_pct:.2f}% impl{r.impl_move_pct:.2f}% credit{r.fill_credit:.2f} net{r.net:+.2f}")
df.to_parquet(f'{C}/event_volcrush_fomc.parquet')
