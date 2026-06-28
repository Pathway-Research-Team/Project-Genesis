# [edge-prosecutor 2026-06-17] finish microstructure-bar + per-year controls (companion to prosecute_rv_dispersion)
import pandas as pd, numpy as np
from scipy import stats
CACHE='ml/experiments/.cache/'
RTH_START=pd.Timestamp('09:30').time(); RTH_END=pd.Timestamp('15:55').time()
def load_rth_5m(f):
    df=pd.read_parquet(CACHE+f); t=df.index
    df=df[(t.time>=RTH_START)&(t.time<=pd.Timestamp('16:00').time())]
    o=df['Open'].resample('5min').first();c=df['Close'].resample('5min').last()
    bars=pd.DataFrame({'Open':o,'Close':c}).dropna(); bt=bars.index
    bars=bars[(bt.time>=RTH_START)&(bt.time<=RTH_END)]
    bars['day']=bars.index.normalize(); return bars
qqq=load_rth_5m('min_QQQ_2019-06-01_2026-06-10.parquet'); iwm=load_rth_5m('min_IWM_2019-06-01_2026-06-10.parquet')
idx=qqq.index.intersection(iwm.index); Q=qqq.loc[idx]; I=iwm.loc[idx]
df=pd.DataFrame({'day':Q['day'],'ca':Q['Close'],'cb':I['Close']},index=idx)
df['ra']=Q.groupby('day')['Close'].transform(lambda x:x/x.iloc[0]-1)
df['rb']=I.groupby('day')['Close'].transform(lambda x:x/x.iloc[0]-1)

def dbb(net,days,n_iter=1000,seed=7):
    d=pd.DataFrame({'r':net,'day':days}); g=d.groupby('day')['r'].agg(['sum','count'])
    rng=np.random.default_rng(seed); m=[]
    for _ in range(n_iter):
        s=rng.choice(len(g),len(g),replace=True); m.append(g['sum'].values[s].sum()/g['count'].values[s].sum())
    return np.percentile(m,2.5),np.percentile(m,97.5)

print('=== CONTROL 1 microstructure: QQQ-IWM GROSS reversion (cost=0) vs bar size & 1-bar entry lag ===')
rows=[]
for k,label in [(1,'5m'),(3,'15m'),(6,'30m')]:
    d=df.iloc[::k].copy() if k>1 else df.copy()
    d['ra']=d.groupby('day')['ca'].transform(lambda x:x/x.iloc[0]-1)
    d['rb']=d.groupby('day')['cb'].transform(lambda x:x/x.iloc[0]-1)
    beta=np.polyfit(d['ra'],d['rb'],1)[0]; z=(d['rb']-beta*d['ra']); z=z/z.std()
    sig=pd.Series(0,index=d.index); sig[z>2.0]=-1; sig[z<-2.0]=+1
    for lag in [False,True]:
        sh1,sh2=(1,2) if lag else (0,1)
        fa=d.groupby('day')['ca'].transform(lambda x:x.shift(-sh2)/x.shift(-sh1)-1)
        fb=d.groupby('day')['cb'].transform(lambda x:x.shift(-sh2)/x.shift(-sh1)-1)
        m=sig!=0; pnl=(sig*(fb-fa))[m]; days=d['day'][m]; pnl=pnl.dropna(); days=days.loc[pnl.index]
        lo,hi=dbb(pnl.values,days.values)
        rows.append(dict(bar=label,lag=lag,n=len(pnl),gross_bp=pnl.mean()*1e4,win=(pnl>0).mean(),
                         ci_lo=lo*1e4,ci_hi=hi*1e4,tp=stats.ttest_1samp(pnl,0).pvalue))
print(pd.DataFrame(rows).to_string(index=False,float_format=lambda x:f'{x:.3f}'))

print('\n=== Regime fragility: QQQ-IWM NET (z=2,hold=6,10bp) by YEAR + drop-best-year ===')
beta=np.polyfit(df['ra'],df['rb'],1)[0]; z=(df['rb']-beta*df['ra']); z=z/z.std()
sig=pd.Series(0,index=df.index); sig[z>2.0]=-1; sig[z<-2.0]=+1
fa=df.groupby('day')['ca'].transform(lambda x:x.shift(-6)/x-1)
fb=df.groupby('day')['cb'].transform(lambda x:x.shift(-6)/x-1)
m=sig!=0; pnl=(sig*(fb-fa))[m]; net=(pnl-10/1e4).dropna()
yr=pd.Series(df.index[m].year,index=pnl.index).loc[net.index]
g=pd.DataFrame({'net_bp':net.values*1e4,'gross_bp':pnl.loc[net.index].values*1e4,'yr':yr.values})
print(g.groupby('yr').agg(n=('net_bp','size'),gross_bp=('gross_bp','mean'),net_bp=('net_bp','mean')).to_string(float_format=lambda x:f'{x:.3f}'))
print('full-sample gross_bp %.3f net_bp %.3f n %d'%(g['gross_bp'].mean(),g['net_bp'].mean(),len(g)))
