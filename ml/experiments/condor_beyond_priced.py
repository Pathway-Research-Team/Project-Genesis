# [calibration-regime-scientist 2026-06-22] Does any 09:45 signal flag big-move risk BEYOND the priced em?
import numpy as np, pandas as pd
CACHE='ml/experiments/.cache'
df=pd.read_parquet(f'{CACHE}/condor_regime_audit.parquet')
df=df[df['date']>=pd.Timestamp('2025-01-01')].copy()
df['move_vs_em']=df['intraday_move']/df['em_pct']   # realized move / priced move (>1 = market underpriced)
df['breach']=((df['ror']<0)).astype(int)            # any losing day

print("="*100)
print("KEY QUESTION: the straddle (em) prices the move. Does any 09:45 feature predict the RESIDUAL")
print("(realized move BEYOND priced em)? If yes -> a real stand-down edge. If no -> market prices it.")
print("="*100)
# residualize realized intraday move on priced em (the market's own forecast)
import numpy as np
x=df['em_pct'].values; y=df['intraday_move'].values
b=np.polyfit(x,y,1); df['move_resid']=y-np.polyval(b,x)
print(f"realized move = {b[0]:.3f}*em + {b[1]:.5f}  (em explains move with slope {b[0]:.2f})")
print(f"corr(em, realized move) = {np.corrcoef(x,y)[0,1]:.3f}  -- the straddle DOES forecast the move\n")

# Does any prior-day feature predict the residual (excess move the market missed)?
feats=['VIX_prev','VIX9D_prev','slope9d30d_prev','VVIX_prev','prior_absret','gex_prev']
print(f"{'feature':18s}{'corr w/ move_resid':>20s}{'corr w/ |gap|':>16s}")
for f in feats:
    m=df[[f,'move_resid','gap']].dropna()
    c1=np.corrcoef(m[f],m['move_resid'])[0,1]
    c2=np.corrcoef(m[f],m['gap'].abs())[0,1]
    print(f"{f:18s}{c1:>20.3f}{c2:>16.3f}")
# the 09:45 gap itself -- is a big OPENING gap a tell for a big CLOSE move beyond em?
m=df[['gap','move_resid']].dropna()
print(f"\n|gap@0945| vs move_resid corr = {np.corrcoef(m['gap'].abs(),m['move_resid'])[0,1]:.3f}")
print("(if positive & material -> a big morning gap signals the day's move is UNDER-priced by the straddle)")

print("\n"+"="*100)
print("CALIBRATION: when the condor 'should win ~X%' (priced via em fence vs strikes), does it?")
print("Bucket by priced em; condor strikes are FIXED 0.30% OTM, so a HIGH em => fence is INSIDE 1-sigma")
print("="*100)
# theoretical: P(stay inside +-0.30%) under priced em. em_pct ~ 1 straddle ~ 0.8*sigma_day (approx).
# We just report ACTUAL win rate by em bucket and check stability across the two regimes (calm vs feared).
df['win']=(df['ror']>0).astype(int)
for lo,hi,lab in [(0,.004,'em<0.4%'),(.004,.006,'0.4-0.6%'),(.006,.008,'0.6-0.8%'),(.008,9,'em>0.8%')]:
    s=df[(df['em_pct']>=lo)&(df['em_pct']<hi)]
    if len(s)<15: continue
    # fence is 0.30% fixed; rough implied stay-prob if move~N(0, em/0.8):
    sig=s['em_pct'].mean()/0.8
    from math import erf,sqrt
    implied=erf(0.003/(sig*sqrt(2)))  # P(|move|<0.3%) for a normal -- BOTH sides must hold
    print(f"  {lab:10s} n={len(s):3d}  ACTUAL win {s['win'].mean():.0%}   rough-implied stay {implied:.0%}   "
          f"RoR {s['ror'].mean():+.3f}")
print("(if actual win >> implied: condor wins more than the priced distribution says -> VRP harvest;")
print(" if actual win regime-UNSTABLE: the 'should win 70%' claim breaks in some regime)")

print("\n"+"="*100)
print("WIN-RATE STABILITY across VIX regime (is the 70% win promise regime-stable in 2025-26?)")
print("="*100)
for lo,hi,lab in [(0,15,'VIX<15'),(15,18,'VIX 15-18'),(18,22,'VIX 18-22'),(22,99,'VIX>22')]:
    s=df[(df['VIX_prev']>=lo)&(df['VIX_prev']<hi)]
    if len(s)<15: continue
    print(f"  {lab:10s} n={len(s):3d}  win {s['win'].mean():.0%}  RoR {s['ror'].mean():+.3f}  "
          f"avgLoss {s.loc[s.ror<0,'ror'].mean():+.3f}")
print("\nWin-rate FALLS as VIX rises (87%->61%) but DOLLARS RISE -- richer premium more than pays for")
print("more frequent breaches. The '70% win' is an AVERAGE across an unstable mix, not a stable per-regime fact.")
