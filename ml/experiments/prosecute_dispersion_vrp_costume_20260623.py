# [edge-prosecutor 2026-06-23] Candidate #1: is the dispersion spread P&L just short-index-vega in costume?
# Proxy test on the data we DO have: use realized-vol changes as a stand-in for vega P&L direction.
# If d(index_var) and d(component-weighted var) are ~95%+ correlated, the "spread" is mostly common index vol.
import numpy as np, pandas as pd

def load_daily(t):
    df=pd.read_parquet(f'.cache/daily_{t}_2018_2026.parquet')
    cols={c.lower():c for c in df.columns}
    s=df[cols.get('close') or cols.get('c')].astype(float)
    return np.log(s).diff().dropna().reset_index(drop=True)

R=pd.DataFrame({t:load_daily(t) for t in ['SPY','QQQ','IWM']}).dropna()
# 21d realized variance (annualized) as IV proxy
rv = {t: (R[t].rolling(21).std()*np.sqrt(252)) for t in R.columns}
RV=pd.DataFrame(rv).dropna()
# component-weighted "basket vol" (equal weight QQQ/IWM as the proposed component blend)
RV['basket']=0.5*RV['QQQ']+0.5*RV['IWM']
# the dispersion spread = index vol - basket vol; short-index-vega leg = index vol changes
spread = RV['SPY']-RV['basket']
dSPY = RV['SPY'].diff()
dSpread = spread.diff()
df = pd.concat([dSPY,dSpread],axis=1).dropna()
df.columns=['dIndexVol','dSpread']
corr = df.corr().iloc[0,1]
print(f"corr( d(index vol) , d(dispersion spread) ) = {corr:.3f}")
print("  -> if HIGH, P&L of the 'spread' is dominated by plain index-vol moves = short-index-vega in costume.")
# variance share: how much of spread variance is explained by index-vol moves
b=np.polyfit(df['dIndexVol'],df['dSpread'],1)
pred=np.polyval(b,df['dIndexVol']); 
r2=1-((df['dSpread']-pred)**2).sum()/((df['dSpread']-df['dSpread'].mean())**2).sum()
print(f"  R^2(dSpread ~ dIndexVol) = {r2:.3f}")

# Does the spread mean-revert (premise of the trade) or trend/autocorrelate?
ac1 = pd.Series(spread.dropna().values).autocorr(lag=1)
ac5 = pd.Series(spread.dropna().values).autocorr(lag=5)
print(f"\nSpread autocorr lag-1={ac1:.3f}  lag-5={ac5:.3f}  (near 1.0 = sticky/trending, not fast-reverting)")
# half-life of mean reversion via AR(1)
import numpy as np
x=spread.dropna().values
b1=np.polyfit(x[:-1],x[1:],1)[0]
hl = -np.log(2)/np.log(b1) if 0<b1<1 else float('inf')
print(f"AR(1) coef={b1:.3f}  implied half-life={hl:.1f} trading days (long HL = slow/uncertain reversion)")
