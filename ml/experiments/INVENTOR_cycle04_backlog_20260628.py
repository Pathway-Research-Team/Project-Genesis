"""
# [inventor 2026-06-28] Cycle 04 untested-signal pre-check (READ-ONLY, throwaway, no plumbing).
# Reason: before declaring the cached OHLCV+VIXY surface exhausted, run cheap offline IC /
#   coin-flip pre-checks on the few signal classes the desk has NOT explicitly killed, framed
#   against the REAL bottleneck (dollar translation = move MAGNITUDE), not just direction.
# Revisit: kill-or-flag each candidate; full record in INVENTOR_proposals / ARCHITECT_LOG.
# Leakage discipline: every predictor uses ONLY info available at the noon decision
#   (RTH bars 09:00-11:59 + prior-day daily/VIXY). Forward = 12:00->16:00 (the LATE Target-B span).
"""
import pandas as pd, numpy as np

def _spearman(x, y):
    x=np.asarray(x,float); y=np.asarray(y,float)
    n=len(x)
    if n<5: return (np.nan,np.nan)
    rx=pd.Series(x).rank().values; ry=pd.Series(y).rank().values
    r=np.corrcoef(rx,ry)[0,1]
    if not np.isfinite(r): return (0.0,1.0)
    # t-approx p-value (two-sided)
    import math
    if abs(r)>=1: return (r,0.0)
    t=r*math.sqrt((n-2)/(1-r*r))
    # normal approx for p
    from math import erfc,sqrt
    p=erfc(abs(t)/sqrt(2))
    return (r,p)
class stats:
    @staticmethod
    def spearmanr(a,b): return _spearman(a,b)
C = "ml/experiments/.cache/"
H = C + "wf_hd_20260619/"

def load_hourly(tk):
    df = pd.read_parquet(f"{H}hourly_{tk}_2005-01-01_2026-06-10.parquet")
    df = df.tz_convert("America/New_York")
    df = df[(df.index.hour >= 9) & (df.index.hour <= 16)]   # RTH-ish
    return df

def day_table(tk):
    df = load_hourly(tk); rows = []
    for d, g in df.groupby(df.index.date):
        g = g.sort_index()
        hrs = g.index.hour
        if not ({9,10,11}.issubset(set(hrs))): continue
        opn = g.iloc[0]["Open"]
        b11 = g[hrs == 11]
        if len(b11) == 0: continue
        ref11 = b11.iloc[0]["Close"]
        eod = g.iloc[-1]["Close"]
        am = g[hrs <= 11]
        am_hi, am_lo = am["High"].max(), am["Low"].min()
        am_vol = am["Volume"].sum()
        rows.append(dict(date=pd.Timestamp(d), opn=opn, ref11=ref11, eod=eod,
                         am_range=(am_hi-am_lo)/opn, am_ret=(ref11-opn)/opn,
                         am_vol=am_vol,
                         fwd_ret=(eod-ref11)/ref11))
    t = pd.DataFrame(rows).set_index("date").sort_index()
    t["fwd_dir"] = np.sign(t["fwd_ret"]); t["fwd_mag"] = t["fwd_ret"].abs()
    t = t[t["fwd_dir"] != 0]
    return t

spy, qqq, iwm = day_table("SPY"), day_table("QQQ"), day_table("IWM")

# daily VIXY + SPY daily for regime / realized-vol predictors (prior-day only)
vixy = pd.read_parquet(C+"daily_VIXY_2018_2026.parquet"); vixy.index = pd.to_datetime(vixy.index)
spyd = pd.read_parquet(C+"daily_SPY_2018_2026.parquet"); spyd.index = pd.to_datetime(spyd.index)
vixy_prev = vixy["Close"].shift(1).reindex(spy.index, method=None)
vixy_chg  = vixy["Close"].pct_change().shift(1).reindex(spy.index)
spy_ret_d = spyd["Close"].pct_change()
vol5 = spy_ret_d.rolling(5).std().shift(1).reindex(spy.index)
spy["vixy_prev"]=vixy_prev; spy["vixy_chg"]=vixy_chg; spy["vol5"]=vol5
s = spy.dropna(subset=["vixy_prev","vol5"]).copy()

print("="*70)
print(f"Sample: SPY noon-decision days w/ VIXY+vol5: n={len(s)}  "
      f"({s.index.min().date()}..{s.index.max().date()})")
print(f"Base fwd_dir up-rate={ (s.fwd_dir>0).mean():.3f}  "
      f"median |fwd move 12->16|={s.fwd_mag.median()*100:.3f}%  mean={s.fwd_mag.mean()*100:.3f}%")
print("Option breakeven for a typical noon-entry 0DTE ~0.30-0.50% underlying move.")

def ic(x,y,name):
    m = np.isfinite(x)&np.isfinite(y)
    r,p = stats.spearmanr(x[m],y[m])
    print(f"  IC[{name:32s}] spearman={r:+.3f} p={p:.3f} n={m.sum()}")
    return r

print("\n--- PRE-CHECK A: MAGNITUDE predictability (the DOLLAR question) ---")
print("Can any noon-available feature predict the SIZE of the afternoon move?")
ic(s.am_range.values, s.fwd_mag.values, "am_range -> |fwd move|")
ic(s.vixy_prev.values, s.fwd_mag.values, "VIXY_prev -> |fwd move|")
ic(s.vol5.values,     s.fwd_mag.values, "realized vol5 -> |fwd move|")
ic(s.am_ret.abs().values, s.fwd_mag.values, "|am_ret| -> |fwd move|")
# top vs bottom VIXY quintile: does high-vol regime lift afternoon move ABOVE breakeven?
q = pd.qcut(s.vixy_prev, 5, labels=False)
hi = s.fwd_mag[q==4]; lo = s.fwd_mag[q==0]
print(f"  VIXY top-quintile median |fwd|={hi.median()*100:.3f}%  bottom={lo.median()*100:.3f}%  "
      f"(breakeven ~0.30-0.50%)")

print("\n--- PRE-CHECK B: VIXY regime as a DIRECTIONAL feature (clean IC) ---")
ic(s.vixy_chg.values, s.fwd_dir.values, "VIXY_chg -> fwd_dir")
ic(s.vixy_prev.values, s.fwd_dir.values, "VIXY_prev -> fwd_dir")
# extreme-VIXY-change coin-flip
for lab,mask in [("VIXY_chg top decile (spike)", s.vixy_chg>s.vixy_chg.quantile(.9)),
                 ("VIXY_chg bot decile (crush)", s.vixy_chg<s.vixy_chg.quantile(.1))]:
    sub=s[mask]; print(f"  {lab:30s} n={len(sub):3d}  fwd up-rate={ (sub.fwd_dir>0).mean():.3f}  "
                       f"mean fwd_ret={sub.fwd_ret.mean()*100:+.3f}%")

print("\n--- PRE-CHECK C: CROSS-ASSET early->SPY-late (confirm M1 kill w/ a number) ---")
j = s.join(qqq[["am_ret"]].rename(columns={"am_ret":"qqq_am"}))\
     .join(iwm[["am_ret"]].rename(columns={"am_ret":"iwm_am"})).dropna(subset=["qqq_am","iwm_am"])
ic(j.am_ret.values, j.fwd_dir.values,  "SPY_am_ret -> SPY_fwd_dir (own)")
ic(j.qqq_am.values, j.fwd_dir.values,  "QQQ_am_ret -> SPY_fwd_dir")
# marginal: residual of QQQ_am after SPY_am, vs SPY_fwd_dir
b = np.polyfit(j.am_ret, j.qqq_am, 1); resid = j.qqq_am - (b[0]*j.am_ret+b[1])
ic(resid.values, j.fwd_dir.values, "QQQ_am RESIDUAL(|SPY_am) -> SPY_fwd_dir")

print("\n--- PRE-CHECK D: relative VOLUME -> direction & magnitude (never IC'd) ---")
amv = s["am_vol"]; amv_z = (amv - amv.rolling(20).mean().shift(1)) / amv.rolling(20).std().shift(1)
s2 = s.assign(amv_z=amv_z).dropna(subset=["amv_z"])
ic(s2.amv_z.values, s2.fwd_dir.values, "am_vol_z -> fwd_dir")
ic(s2.amv_z.values, s2.fwd_mag.values, "am_vol_z -> |fwd move|")

print("\n--- PRE-CHECK E: futures ES daily overnight gap (settle-only) -> SPY dir ---")
es = pd.read_parquet(C+"fut_ES.parquet"); es.index = pd.to_datetime(es.index)
es_on = es["close"].pct_change().shift(0)  # daily settle change; proxy for o/n drift
# align to SPY open->close-from-noon? overnight ES vs SPY same-day full dir
spy_dd = spyd.assign(d2d=spyd["Close"].pct_change())
es_al = es_on.reindex(spy_dd.index, method="ffill")
mm = np.isfinite(es_al)&np.isfinite(spy_dd.d2d)
r,p = stats.spearmanr(es_al[mm].shift(1).dropna(), spy_dd.d2d[mm].iloc[1:])
print(f"  IC[ES_settle_chg(t-1) -> SPY day_ret(t)] spearman={r:+.3f} p={p:.3f}  "
      f"(daily settle only; no intraday o/n session cached)")

print("\n"+"="*70)
print("VERDICT printed above; interpretation in the report.")

# ===================================================================
# [inventor 2026-06-28] CYCLE 04 VERDICT (signed throwaway, READ-ONLY)
# -------------------------------------------------------------------
# DIRECTION (the mission target) is a coin flip from EVERY cached feature:
#   B VIXY_chg->dir   IC +0.002 (p.93); spike/crush deciles 49% up = flat  -> KILL (confirms VIX-spike kill)
#   C QQQ_am RESIDUAL|SPY -> SPY dir  IC +0.009 (p.69)                      -> KILL (confirms M1 cross-asset kill)
#   D am_vol_z -> dir  IC -0.046 (contrarian, lone p<.05 of 10 = false-pos) -> KILL
#   E ES settle(t-1) -> SPY dir  IC +0.015 (p.51); cache is DAILY-SETTLE only-> KILL (not real o/n data)
#   All |IC|<=0.05 = inside expected-false-positive band. No untested directional class survives.
#
# MAGNITUDE (the dollar bottleneck) IS predictable but it is NOT new and NOT directional:
#   am_range->|move| IC +0.344 ; vol5->|move| +0.278 ; VIXY_prev->|move| +0.144 ; vol_z->|move| +0.140
#   BUT median afternoon move 0.278% < option breakeven ~0.30-0.50%; top vol-quintile only 0.351%
#   (and the cost wedge WIDENS with vol). = the gamma-range result restated. Explains why >80%
#   direction pays ~0 dollars. Only residual lever = an OHLCV-only expected-MOVE gate on the
#   EXISTING V6 direction (route: calibration-regime-scientist + options-economist). Prior: nets ~0.
#
# CONCLUSION: cached OHLCV+VIXY+futures-settle surface is EXHAUSTED for direction and the VRP
# seller is dead. No new lead. Forward paths = live-ledger proof (PW2) + genuinely NEW data
# (trade-level equity tape; intraday breadth/TICK; real I:VIX term structure). Not the daily
# 'futures' cache (settle-only) and NOT a GEX/option-flow vendor (already in hand via Theta; killed).
# ===================================================================
